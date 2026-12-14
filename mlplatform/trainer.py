"""모델 학습과 성능 평가."""
import torch
from torch import nn
from torch.utils.data import DataLoader

from mlplatform.dataset import find_classes, load_samples, to_dataset
from mlplatform.model import build_model, load_template

OPTIMIZERS = {'adam': torch.optim.Adam, 'sgd': torch.optim.SGD}


def evaluate(model, dataset, task, loss_function):
    """평가 데이터의 손실과 성능 지표(분류: 정확도, 회귀: RMSE·MAE)를 구한다."""
    inputs, targets = dataset.tensors
    model.eval()
    with torch.no_grad():
        outputs = model(inputs)
    metrics = {'test_loss': round(loss_function(outputs, targets).item(), 4)}
    if task == 'classification':
        metrics['accuracy'] = round((outputs.argmax(dim=1) == targets).float().mean().item(), 4)
    else:
        errors = outputs - targets
        metrics['rmse'] = round(errors.pow(2).mean().sqrt().item(), 4)
        metrics['mae'] = round(errors.abs().mean().item(), 4)
    return metrics


def fit(model, train_set, test_set, task, epochs, batch_size, lr, optimizer='adam', log=print):
    loss_function = nn.CrossEntropyLoss() if task == 'classification' else nn.MSELoss()
    optimizer = OPTIMIZERS[optimizer](model.parameters(), lr=lr)
    loader = DataLoader(train_set, batch_size=batch_size, shuffle=True)

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        for inputs, targets in loader:
            optimizer.zero_grad()
            loss = loss_function(model(inputs), targets)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(inputs)
        if epoch == 1 or epoch % 5 == 0 or epoch == epochs:
            log(f'epoch {epoch:3d}/{epochs}  train_loss={total_loss / len(train_set):.4f}')

    return {'train_loss': round(total_loss / len(train_set), 4), **evaluate(model, test_set, task, loss_function)}


def run_training(client, train_paths, test_paths, task='classification', template='mlp', settings=None, log=print):
    """Mobius 의 학습·평가 데이터로 템플릿 모델을 학습하고 결과를 반환한다.

    settings 로 템플릿의 기본 학습 설정(epochs, batch_size, lr, optimizer)을 바꿀 수 있다.
    반환값은 (학습된 모델, 학습 결과) 이다.
    """
    template = load_template(template)
    training = {**template.get('training', {}),
                **{key: value for key, value in (settings or {}).items() if value is not None}}

    train_samples = load_samples(client, train_paths)
    test_samples = load_samples(client, test_paths)
    classes = find_classes(train_samples, test_samples) if task == 'classification' else None
    train_set = to_dataset(train_samples, task, classes)
    test_set = to_dataset(test_samples, task, classes)
    log(f'데이터: 학습 {len(train_set)}건, 평가 {len(test_set)}건, 입력 형태 {list(train_set.tensors[0].shape[1:])}')

    torch.manual_seed(int(training.get('seed', 0)))
    model = build_model(template, train_set.tensors[0].shape[1:], len(classes) if classes else 1)
    metrics = fit(model, train_set, test_set, task, int(training['epochs']), int(training['batch_size']),
                  float(training['lr']), training.get('optimizer', 'adam'), log)

    result = {
        'task': task,
        'template': template['name'],
        'training': {key: training[key] for key in ('epochs', 'batch_size', 'lr', 'optimizer') if key in training},
        'samples': {'train': len(train_set), 'test': len(test_set)},
        'metrics': metrics,
    }
    if classes:
        result['classes'] = classes
    return model, result
