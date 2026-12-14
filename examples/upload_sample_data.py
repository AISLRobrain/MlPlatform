#!/usr/bin/env python3
"""예제 학습 데이터를 Mobius 컨테이너에 올린다.

잡음이 섞인 세 종류의 파형(sine, square, sawtooth)을 만들어
{"data": [...], "label": ...} 형식의 contentInstance 로 저장한다.
회귀(--task regression)에서는 사인파의 진폭을 label 로 쓴다.

예)
  python examples/upload_sample_data.py --create \\
      --train /Mobius/demo_service/sensor1/train/p1 --test /Mobius/demo_service/sensor1/test/p1
"""
import argparse
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mlplatform.mobius import MOBIUS_URL, MobiusClient  # noqa: E402

WAVEFORMS = {
    'sine': lambda phase: math.sin(phase),
    'square': lambda phase: 1.0 if math.sin(phase) >= 0 else -1.0,
    'sawtooth': lambda phase: (phase % (2 * math.pi)) / math.pi - 1.0,
}


def make_sample(task, length, generator):
    offset = generator.uniform(0, 2 * math.pi)
    if task == 'classification':
        label, amplitude = generator.choice(list(WAVEFORMS)), 1.0
    else:
        label = amplitude = round(generator.uniform(0.5, 2.0), 3)
    waveform = WAVEFORMS[label if task == 'classification' else 'sine']
    data = [round(amplitude * waveform(offset + 4 * math.pi * index / length) + generator.gauss(0, 0.15), 4)
            for index in range(length)]
    return {'data': data, 'label': label}


def ensure_container(client, path):
    """경로의 AE 와 컨테이너가 없으면 만든다. (/{CSE}/{AE}/{컨테이너}/...)"""
    cse, application, *containers = path.strip('/').split('/')
    client.create_application(f'/{cse}', application)
    parent = f'/{cse}/{application}'
    for container in containers:
        client.create_container(parent, container)
        parent = f'{parent}/{container}'


def upload(client, path, count, task, length, generator):
    for _ in range(count):
        client.create_content_instance(path, make_sample(task, length, generator))
    print(f'{path}: {count}건 저장')


def main():
    parser = argparse.ArgumentParser(description='예제 학습 데이터 업로드')
    parser.add_argument('--train', required=True, help='학습 데이터 컨테이너 경로')
    parser.add_argument('--test', required=True, help='평가 데이터 컨테이너 경로')
    parser.add_argument('--train-count', type=int, default=150)
    parser.add_argument('--test-count', type=int, default=45)
    parser.add_argument('--length', type=int, default=64, help='표본 하나의 측정값 개수')
    parser.add_argument('--task', choices=('classification', 'regression'), default='classification')
    parser.add_argument('--create', action='store_true', help='경로의 AE·컨테이너가 없으면 생성')
    parser.add_argument('--mobius-url', default=MOBIUS_URL)
    parser.add_argument('--seed', type=int, default=0)
    options = parser.parse_args()

    client = MobiusClient(options.mobius_url)
    generator = random.Random(options.seed)
    for path, count in ((options.train, options.train_count), (options.test, options.test_count)):
        if options.create:
            ensure_container(client, path)
        upload(client, path, count, options.task, options.length, generator)


if __name__ == '__main__':
    main()
