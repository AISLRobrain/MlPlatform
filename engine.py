#!/usr/bin/env python3
"""AIoT 데이터 플랫폼 연동 학습 엔진.

데이터 플랫폼(Service Manager)의 `POST /run/ml-engine` 요청은 Kafka 학습 요청 메시지로 전달된다.
엔진은 메시지에 담긴 센서별 학습·평가 데이터 경로(Mobius)로 모델을 학습하고,
결과를 Mobius 의 센서 리소스 아래 result 컨테이너에 기록한 뒤 Kafka 로 완료를 알린다.
"""
import json
import logging
import os
import uuid

from kafka import KafkaConsumer, KafkaProducer

from mlplatform.mobius import MobiusClient
from mlplatform.trainer import run_training

KAFKA_BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
KAFKA_REQUEST_TOPIC = os.getenv('KAFKA_REQUEST_TOPIC', 'notification.request.engine.ml')
KAFKA_RESPONSE_TOPIC = os.getenv('KAFKA_RESPONSE_TOPIC', 'notification.response.engine.ml')
KAFKA_GROUP_ID = os.getenv('KAFKA_GROUP_ID', 'ml_engine')
ML_TASK = os.getenv('ML_TASK', 'classification')
ML_TEMPLATE = os.getenv('ML_TEMPLATE', 'mlp')
RESULT_CONTAINER = os.getenv('RESULT_CONTAINER', 'result')
ENGINE_TYPE = 'ml-engine'

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger(ENGINE_TYPE)


def find_path(paths, sensor_id):
    """경로 목록에서 해당 센서의 경로(/{CSE}/{serviceId}/{sensorId}/...)를 찾는다."""
    return next(path for path in paths if f'/{sensor_id}/' in path)


def train_service(client, service_id, content):
    """학습 요청 한 건을 처리한다. 센서마다 모델을 학습하고 결과를 Mobius 에 기록한다."""
    resources = content['dataResourceInformation']['ioTPlatformInformation']
    hyper_param = content.get('hyperParam') or {}
    task = hyper_param.get('task', ML_TASK)
    template = hyper_param.get('template', ML_TEMPLATE)

    results = []
    for sensor_id in content['sensorParam']:
        train_path = find_path(resources['trainDataPath'], sensor_id)
        test_path = find_path(resources['testDataPath'], sensor_id)
        logger.info(f'[{service_id}/{sensor_id}] 학습 시작: template={template}, task={task}, train={train_path}')

        _, result = run_training(client, [train_path], [test_path], task, template, hyper_param, logger.info)
        result.update(serviceId=service_id, sensorId=sensor_id, parameterId=train_path.rstrip('/').split('/')[-1])

        sensor_path = train_path.split('/train/')[0]
        client.create_container(sensor_path, RESULT_CONTAINER)
        client.create_content_instance(f'{sensor_path}/{RESULT_CONTAINER}', result)
        logger.info(f'[{service_id}/{sensor_id}] 학습 완료: {result["metrics"]} -> {sensor_path}/{RESULT_CONTAINER}')
        results.append(result)
    return results


def main():
    client = MobiusClient()
    consumer = KafkaConsumer(KAFKA_REQUEST_TOPIC, bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS, group_id=KAFKA_GROUP_ID,
                             key_deserializer=lambda key: key.decode('utf-8') if key else None,
                             value_deserializer=lambda value: json.loads(value.decode('utf-8')))
    producer = KafkaProducer(bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                             key_serializer=lambda key: key.encode('utf-8'),
                             value_serializer=lambda value: json.dumps(value).encode('utf-8'))
    logger.info(f'학습 요청 대기: topic={KAFKA_REQUEST_TOPIC}, mobius={client.base_url}')

    for message in consumer:
        service_id = message.key or 'unknown'
        response = {'serviceId': service_id, 'engineType': ENGINE_TYPE}
        try:
            response.update(state='Done', results=train_service(client, service_id, message.value['content']))
        except Exception as error:
            logger.exception(f'[{service_id}] 학습 실패')
            response.update(state='Failed', message=str(error))

        producer.send(KAFKA_RESPONSE_TOPIC, key=service_id, value={
            'eventId': str(uuid.uuid4()), 'eventTransId': message.value.get('eventTransId'),
            'fromSystemName': ENGINE_TYPE, 'toSystemName': 'EAI',
            'contentType': 'application/json', 'messageType': 'response', 'content': response,
        })
        producer.flush()


if __name__ == '__main__':
    main()
