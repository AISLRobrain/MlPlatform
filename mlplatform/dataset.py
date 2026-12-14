"""Mobius 에 저장된 센서 데이터를 학습용 데이터셋으로 바꾼다.

contentInstance 의 con 은 {"data": [...], "label": ...} 형식이어야 한다.
  - data  : 센서 측정값 (1차원 배열 또는 [채널][길이] 2차원 배열)
  - label : 분류에서는 클래스 값, 회귀에서는 실수 값
"""
import json

import torch
from torch.utils.data import TensorDataset

TASKS = ('classification', 'regression')


def load_samples(client, paths):
    """컨테이너 경로 목록에서 (data, label) 표본을 모은다."""
    samples = []
    for path in paths:
        for instance in client.get_content_instances(path):
            content = instance.get('con')
            if isinstance(content, str):
                content = json.loads(content)
            if not isinstance(content, dict) or 'data' not in content or 'label' not in content:
                raise ValueError(f'{path}: con 은 {{"data": ..., "label": ...}} 형식이어야 합니다.')
            samples.append((content['data'], content['label']))
    if not samples:
        raise ValueError(f'학습 데이터가 없습니다: {paths}')
    return samples


def find_classes(*sample_lists):
    """분류 작업의 클래스 목록. 학습·평가 데이터에 나타난 label 을 정렬해 번호를 매긴다."""
    return sorted({str(label) for samples in sample_lists for _, label in samples})


def to_dataset(samples, task, classes=None):
    inputs = torch.tensor([data for data, _ in samples], dtype=torch.float32)
    if task == 'classification':
        targets = torch.tensor([classes.index(str(label)) for _, label in samples], dtype=torch.long)
    else:
        targets = torch.tensor([[float(label)] for _, label in samples], dtype=torch.float32)
    return TensorDataset(inputs, targets)
