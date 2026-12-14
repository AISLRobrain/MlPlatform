#!/usr/bin/env python3
"""AIoT 데이터 플랫폼 연동 예제.

데이터 플랫폼(Service Manager)에 서비스를 등록하고, Mobius 의 학습·평가 데이터 컨테이너에
예제 데이터를 넣은 뒤, 데이터 플랫폼에 학습을 요청하여 학습 엔진의 결과를 Mobius 에서 확인한다.

  [1] 서비스 등록           POST /setup
  [2] 파라미터 등록         POST /update/parameters   (hyperParam 으로 모델 템플릿·학습 설정 전달)
  [3] 예제 학습 데이터 저장  Mobius  .../train/{parameterId}, .../test/{parameterId}
  [4] 학습 요청             POST /run/ml-engine       (Kafka 로 학습 엔진에 전달)
  [5] 학습 결과 확인         Mobius  .../{sensorId}/result

실행 전에 데이터 플랫폼과 학습 엔진(docker compose up -d)이 떠 있어야 한다.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from examples.upload_sample_data import upload  # noqa: E402
from mlplatform.mobius import CONTAINER, MOBIUS_URL, MobiusClient  # noqa: E402


def wait_until(condition, timeout, description):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = condition()
        if value:
            return value
        time.sleep(2)
    sys.exit(f'시간 초과: {description}')


def main():
    parser = argparse.ArgumentParser(description='AIoT 데이터 플랫폼 연동 예제')
    parser.add_argument('--service-manager', default='http://localhost:9090')
    parser.add_argument('--mobius-url', default=MOBIUS_URL)
    parser.add_argument('--cse', default='Mobius', help='Mobius CSEBase 이름')
    parser.add_argument('--service-id', default=f'ml_demo_{int(time.time())}')
    parser.add_argument('--sensors', type=int, default=2)
    parser.add_argument('--template', default='cnn1d')
    parser.add_argument('--epochs', type=int, default=40)
    options = parser.parse_args()

    client = MobiusClient(options.mobius_url)
    sensors = [f'sensor{index + 1}' for index in range(options.sensors)]
    service_path = f'/{options.cse}/{options.service_id}'

    print(f'[1] 서비스 등록: {options.service_id} (센서 {len(sensors)}개)')
    response = requests.post(f'{options.service_manager}/setup', timeout=30, json={
        'serviceId': options.service_id,
        'sensorType': 'radar',
        'sensorParam': [{sensor: {'range': {'min': 0, 'max': 10}}} for sensor in sensors],
        'optimizationParam': {}, 'hyperParam': {}, 'filterParam': {},
        'sensingStopCondition': {'stopCondition': 'count', 'stopConditionValue': 100},
        'sensorTargets': {sensor: 'target' for sensor in sensors},
    })
    response.raise_for_status()

    print(f'[2] 파라미터 등록: template={options.template}, epochs={options.epochs}')
    parameters = {
        'serviceId': options.service_id,
        'sensorParam': {sensor: {'range': 5 + index} for index, sensor in enumerate(sensors)},
        'filterParam': {},
        'hyperParam': {'template': options.template, 'epochs': options.epochs},
    }
    # 서비스 메타데이터는 등록 직후 비동기로 저장되므로 저장이 끝날 때까지 다시 시도한다.
    wait_until(lambda: requests.post(f'{options.service_manager}/update/parameters', json=parameters,
                                     timeout=30).status_code == 200, 60, '파라미터 등록')

    def data_containers():
        """센서별 (학습, 평가) 데이터 컨테이너 경로. 파라미터 컨테이너가 모두 생길 때까지 None."""
        found = {}
        for sensor in sensors:
            train = [path for path in client.discover(f'{service_path}/{sensor}/train', CONTAINER)
                     if path.count('/') == 5]
            test = [path for path in client.discover(f'{service_path}/{sensor}/test', CONTAINER)
                    if path.count('/') == 5]
            if not train or not test:
                return None
            found[sensor] = (train[-1], test[-1])
        return found

    containers = wait_until(data_containers, 60, '학습·평가 데이터 컨테이너 생성')

    # 데이터 플랫폼이 만든 컨테이너는 최대 저장 크기(mbs)가 정해져 있어, 그 안에 들어가는 분량만 저장한다.
    print('[3] 예제 학습 데이터 저장')
    generator = random.Random(0)
    for train_path, test_path in containers.values():
        upload(client, train_path, 80, 'classification', 16, generator)
        upload(client, test_path, 24, 'classification', 16, generator)

    print('[4] 학습 요청: POST /run/ml-engine')
    requests.post(f'{options.service_manager}/run/ml-engine', json={'serviceId': options.service_id},
                  timeout=30).raise_for_status()

    print('[5] 학습 결과 확인')
    for sensor in sensors:
        result_path = f'{service_path}/{sensor}/result'

        def result():
            try:
                return client.get_content_instances(result_path)
            except requests.HTTPError:
                return None

        latest = wait_until(result, 300, f'{sensor} 학습 결과')[-1]['con']
        print(f'    {result_path}')
        print('    ' + json.dumps({key: latest[key] for key in ('template', 'samples', 'metrics')},
                                  ensure_ascii=False))


if __name__ == '__main__':
    main()
