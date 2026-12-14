"""모델 템플릿(JSON)으로 신경망 모델을 구성한다.

템플릿은 계층 목록(layers)과 기본 학습 설정(training)으로 이루어진다.
입력 크기는 학습 데이터에서, 출력 크기는 작업(분류: 클래스 수, 회귀: 1)에서 정해지므로
같은 템플릿을 서로 다른 센서 데이터에 그대로 쓸 수 있다.
"""
import json
from pathlib import Path

import torch
from torch import nn

TEMPLATE_DIR = Path(__file__).parent / 'templates'

ACTIVATIONS = {'ReLU': nn.ReLU, 'Tanh': nn.Tanh, 'Sigmoid': nn.Sigmoid, 'GELU': nn.GELU}
LAYERS = {
    'Linear': lambda spec: nn.LazyLinear(spec['out_features']),
    'Conv1d': lambda spec: nn.LazyConv1d(spec['out_channels'], spec['kernel_size'],
                                         stride=spec.get('stride', 1), padding=spec.get('padding', 0)),
    'MaxPool1d': lambda spec: nn.MaxPool1d(spec['kernel_size']),
    'AdaptiveAvgPool1d': lambda spec: nn.AdaptiveAvgPool1d(spec['output_size']),
    'Dropout': lambda spec: nn.Dropout(spec.get('p', 0.5)),
    'Flatten': lambda spec: nn.Flatten(),
    # [배치, 길이] 형태의 1차원 센서 데이터에 채널 축을 더해 [배치, 1, 길이] 로 만든다.
    'AddChannel': lambda spec: nn.Unflatten(1, (1, -1)),
}


def list_templates():
    return sorted(path.stem for path in TEMPLATE_DIR.glob('*.json'))


def load_template(name):
    """템플릿 이름(기본 제공) 또는 JSON 파일 경로로 템플릿을 읽는다."""
    path = Path(name) if str(name).endswith('.json') else TEMPLATE_DIR / f'{name}.json'
    if not path.exists():
        raise ValueError(f'모델 템플릿을 찾을 수 없습니다: {name} (기본 제공: {", ".join(list_templates())})')
    return json.loads(path.read_text(encoding='utf-8'))


def build_model(template, sample_shape, output_size):
    layers = []
    for spec in template['layers']:
        kind = spec['type']
        if kind == 'Output':
            layers.append(nn.LazyLinear(output_size))
        elif kind in LAYERS:
            layers.append(LAYERS[kind](spec))
        else:
            raise ValueError(f'지원하지 않는 계층입니다: {kind}')
        if spec.get('activation'):
            layers.append(ACTIVATIONS[spec['activation']]())

    model = nn.Sequential(*layers)
    # 입력 크기를 지정하지 않은(Lazy) 계층의 크기를 표본 형태로 확정한다.
    model.eval()
    with torch.no_grad():
        model(torch.zeros(1, *sample_shape))
    return model
