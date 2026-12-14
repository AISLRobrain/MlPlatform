#!/usr/bin/env python3
"""Mobius 에 저장된 센서 데이터로 모델을 한 번 학습하고 평가한다.

예)
  python train.py --train /Mobius/demo_service/sensor1/train/p1 \\
                  --test  /Mobius/demo_service/sensor1/test/p1 --template cnn1d
"""
import argparse
import json

import torch

from mlplatform.dataset import TASKS
from mlplatform.mobius import MOBIUS_URL, MobiusClient
from mlplatform.model import list_templates
from mlplatform.trainer import run_training


def main():
    parser = argparse.ArgumentParser(description='Mobius 학습 데이터 기반 모델 학습·평가')
    parser.add_argument('--train', nargs='+', required=True, help='학습 데이터 컨테이너 경로 (여러 개 가능)')
    parser.add_argument('--test', nargs='+', required=True, help='평가 데이터 컨테이너 경로 (여러 개 가능)')
    parser.add_argument('--task', choices=TASKS, default='classification')
    parser.add_argument('--template', default='mlp',
                        help=f'모델 템플릿 이름({", ".join(list_templates())}) 또는 JSON 파일 경로')
    parser.add_argument('--epochs', type=int)
    parser.add_argument('--batch-size', type=int)
    parser.add_argument('--lr', type=float)
    parser.add_argument('--mobius-url', default=MOBIUS_URL)
    parser.add_argument('--save', help='학습된 모델 가중치를 저장할 파일 경로 (.pt)')
    options = parser.parse_args()

    settings = {'epochs': options.epochs, 'batch_size': options.batch_size, 'lr': options.lr}
    model, result = run_training(MobiusClient(options.mobius_url), options.train, options.test,
                                 options.task, options.template, settings)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if options.save:
        torch.save(model.state_dict(), options.save)
        print(f'모델 저장: {options.save}')


if __name__ == '__main__':
    main()
