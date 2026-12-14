# MlPlatform - Mobius 연동 AI 학습 플랫폼

oneM2M 표준 IoT 플랫폼(KETI Mobius)에 모인 센서 데이터로 AI 모델을 학습하고 평가하는 간단한 학습 플랫폼

> MlPlatform 은 IoTOcean 오픈소스에 등록된 [AIoT Data Platform](https://developers.iotocean.org/opensource/aiot-data-platform)과 함께 사용합니다.
> 데이터 플랫폼이 Mobius 에 수집한 학습 데이터를 그대로 읽어 학습하며, 두 플랫폼은 Mobius 리소스를 인터페이스로 연동됩니다.

![MlPlatform 연동 구조](./docs/images/architecture.png)

## 목차
- [소개](#소개)
- [AIoT 데이터 플랫폼과의 연동](#aiot-데이터-플랫폼과의-연동)
- [빠른 시작](#빠른-시작)
- [학습 데이터 형식](#학습-데이터-형식)
- [모델 템플릿](#모델-템플릿)
- [학습 실행](#학습-실행)
- [데이터 플랫폼 연동 학습 엔진](#데이터-플랫폼-연동-학습-엔진)
- [설정](#설정)
- [디렉터리 구조](#디렉터리-구조)
- [버전](#버전)
- [라이선스](#라이선스)
- [참고 자료](#참고-자료)

---

## 소개

AIoT 데이터 플랫폼은 센서 데이터를 Mobius 의 oneM2M 리소스로 수집·관리합니다.
MlPlatform 은 그 다음 단계로, Mobius 에 저장된 학습·평가 데이터를 읽어 AI 모델을 학습하고 성능을 평가합니다.

### 주요 특징
- Mobius 컨테이너에 저장된 센서 데이터(contentInstance)를 학습·평가 데이터셋으로 변환
- JSON 모델 템플릿(MLP, 1D-CNN)으로 모델 구성. 입력·출력 크기는 데이터에서 자동으로 결정
- 분류·회귀 모델 학습과 성능 평가(정확도, RMSE·MAE)
- 데이터 플랫폼의 학습 요청(Kafka)을 받아 센서별로 학습하고, 결과를 Mobius 에 기록
- Docker Compose 로 학습 엔진 실행, 데이터 플랫폼 연동 예제 제공

---

## AIoT 데이터 플랫폼과의 연동

| 구분 | 인터페이스 | 내용 |
|------|------|------|
| 학습·평가 데이터 | Mobius `/{CSE}/{serviceId}/{sensorId}/train/{parameterId}`, `.../test/{parameterId}` | 데이터 플랫폼이 만든 컨테이너에 센서가 저장한 데이터를 읽음 |
| 학습 요청 | Kafka `notification.request.engine.ml` | 데이터 플랫폼의 `POST /run/ml-engine` 요청이 전달됨 (서비스 ID, 데이터 경로, 학습 설정) |
| 학습 설정 | 요청 메시지의 `hyperParam` | 데이터 플랫폼의 `POST /update/parameters` 에서 지정한 모델 템플릿·학습 설정 |
| 학습 결과 | Mobius `/{CSE}/{serviceId}/{sensorId}/result` | 센서별 학습 결과(성능 지표)를 contentInstance 로 기록 |
| 완료 응답 | Kafka `notification.response.engine.ml` | 학습 완료 여부와 결과 요약 |

데이터 플랫폼의 설치와 사용법은 [AIoT Data Platform](https://developers.iotocean.org/opensource/aiot-data-platform) 페이지를 참고하세요.

---

## 빠른 시작

### 데이터 플랫폼과 함께 실행 (Docker)

데이터 플랫폼(Service Manager, Mobius, Kafka)이 Docker Compose 로 실행 중인 환경에서 학습 엔진을 같은 네트워크에 붙입니다.

```bash
git clone https://github.com/AISLRobrain/MlPlatform.git
cd MlPlatform
docker compose up -d --build      # 학습 엔진 실행

# 서비스 등록 → 예제 데이터 저장 → 학습 요청 → 학습 결과 확인
docker compose run --rm ml-engine python examples/run_with_dataplatform.py \
    --service-manager http://servicemanager:9090
```

```
[1] 서비스 등록: ml_demo_1797258669 (센서 2개)
[2] 파라미터 등록: template=cnn1d, epochs=40
[3] 예제 학습 데이터 저장
[4] 학습 요청: POST /run/ml-engine
[5] 학습 결과 확인
    /Mobius/ml_demo_1797258669/sensor1/result
    {"template": "cnn1d", "samples": {"train": 80, "test": 24}, "metrics": {"train_loss": 0.0444, "test_loss": 0.1108, "accuracy": 0.9583}}
```

접속 주소가 다르면 [설정](#설정)의 환경 변수로 바꿉니다.

### Mobius 만으로 실행 (Python)

Python 3.10 이상과 접속 가능한 Mobius 가 필요합니다.

```bash
git clone https://github.com/AISLRobrain/MlPlatform.git
cd MlPlatform
pip install -r requirements.txt
export MOBIUS_URL=http://localhost:7579

# 예제 학습 데이터(세 종류 파형)를 Mobius 에 저장
python examples/upload_sample_data.py --create \
    --train /Mobius/demo_service/sensor1/train/p1 --test /Mobius/demo_service/sensor1/test/p1

# 학습 및 평가
python train.py --template cnn1d \
    --train /Mobius/demo_service/sensor1/train/p1 --test /Mobius/demo_service/sensor1/test/p1
```

---

## 학습 데이터 형식

학습·평가 데이터는 Mobius 컨테이너의 contentInstance 로 저장하며, `con` 은 다음 형식입니다.

```json
{"data": [0.12, 0.87, 0.95, 0.31], "label": "sine"}
```

| 항목 | 설명 |
|------|------|
| `data` | 센서 측정값. 1차원 배열 또는 `[채널][길이]` 2차원 배열. 한 컨테이너 안에서는 형태가 같아야 함 |
| `label` | 분류: 클래스 값(문자열·숫자), 회귀: 실수 값 |

분류 작업의 클래스 목록은 학습·평가 데이터에 나타난 `label` 값으로 정해집니다.

컨테이너에 최대 저장 크기(`mbs`)나 최대 개수(`mni`)가 설정되어 있으면 Mobius 는 한도를 넘는 오래된 데이터부터 지웁니다.
학습에는 컨테이너에 남아 있는 데이터만 사용되므로, 수집할 데이터 분량에 맞게 한도를 확인하세요.

---

## 모델 템플릿

모델 템플릿은 계층 목록(`layers`)과 기본 학습 설정(`training`)을 담은 JSON 파일입니다.
입력 크기는 학습 데이터에서, 출력 크기는 작업(분류: 클래스 수, 회귀: 1)에서 정해지므로 같은 템플릿을 서로 다른 센서 데이터에 그대로 쓸 수 있습니다.

| 템플릿 | 구성 | 용도 |
|------|------|------|
| `mlp` | Linear(64) → Linear(32) → Output | 길이가 짧은 측정값, 추출된 특징값 |
| `cnn1d` | Conv1d(16) → Conv1d(32) → Linear(32) → Output | 파형 형태의 시계열 센서 데이터 |

```json
{
  "name": "mlp",
  "layers": [
    {"type": "Flatten"},
    {"type": "Linear", "out_features": 64, "activation": "ReLU"},
    {"type": "Dropout", "p": 0.1},
    {"type": "Linear", "out_features": 32, "activation": "ReLU"},
    {"type": "Output"}
  ],
  "training": {"epochs": 30, "batch_size": 16, "lr": 0.001, "optimizer": "adam"}
}
```

- 사용할 수 있는 계층: `Linear`, `Conv1d`, `MaxPool1d`, `AdaptiveAvgPool1d`, `Dropout`, `Flatten`, `AddChannel`, `Output`
- `AddChannel` 은 1차원 측정값에 채널 축을 더하고, `Output` 은 작업에 맞는 출력 계층을 만듭니다.
- 활성 함수(`activation`): `ReLU`, `Tanh`, `Sigmoid`, `GELU`
- 새 템플릿은 `mlplatform/templates/` 에 JSON 파일로 추가하거나, 파일 경로를 직접 지정해 사용합니다.

---

## 학습 실행

`train.py` 는 Mobius 의 학습·평가 데이터 컨테이너를 지정해 모델을 한 번 학습하고 평가합니다.

```bash
python train.py --template cnn1d \
    --train /Mobius/demo_service/sensor1/train/p1 --test /Mobius/demo_service/sensor1/test/p1
```

```
데이터: 학습 150건, 평가 45건, 입력 형태 [64]
epoch   5/30  train_loss=1.0041
epoch  30/30  train_loss=0.0094
{
  "task": "classification",
  "template": "cnn1d",
  "training": {"epochs": 30, "batch_size": 16, "lr": 0.001, "optimizer": "adam"},
  "samples": {"train": 150, "test": 45},
  "metrics": {"train_loss": 0.0094, "test_loss": 0.0116, "accuracy": 1.0},
  "classes": ["sawtooth", "sine", "square"]
}
```

| 옵션 | 설명 | 기본값 |
|------|------|------|
| `--train`, `--test` | 학습·평가 데이터 컨테이너 경로 (여러 개 지정 가능) | 필수 |
| `--task` | `classification` 또는 `regression` | `classification` |
| `--template` | 모델 템플릿 이름 또는 JSON 파일 경로 | `mlp` |
| `--epochs`, `--batch-size`, `--lr` | 템플릿의 기본 학습 설정을 바꿈 | 템플릿 값 |
| `--mobius-url` | Mobius 주소 | `MOBIUS_URL` |
| `--save` | 학습된 모델 가중치 저장 경로(`.pt`) | 저장 안 함 |

성능 지표는 분류에서 정확도(`accuracy`), 회귀에서 `rmse`·`mae` 입니다.

---

## 데이터 플랫폼 연동 학습 엔진

`engine.py` 는 데이터 플랫폼의 학습 요청을 기다리다가, 요청이 오면 센서별로 모델을 학습합니다.

```bash
export MOBIUS_URL=http://localhost:7579
export KAFKA_BOOTSTRAP_SERVERS=localhost:9092
python engine.py
```

1. 데이터 플랫폼에 `POST /run/ml-engine` 을 요청하면 Kafka `notification.request.engine.ml` 로 학습 요청이 전달됩니다.
2. 엔진은 요청에 담긴 센서별 학습·평가 데이터 경로(`trainDataPath`, `testDataPath`)의 데이터를 Mobius 에서 읽어 학습합니다.
3. 센서마다 결과를 Mobius `/{CSE}/{serviceId}/{sensorId}/result` 컨테이너에 기록합니다.
4. Kafka `notification.response.engine.ml` 로 완료(`Done`) 또는 실패(`Failed`)를 알립니다.

### 학습 설정 (hyperParam)

데이터 플랫폼의 `POST /update/parameters` 요청에서 `hyperParam` 으로 학습 설정을 지정합니다. 지정하지 않은 값은 엔진 기본값과 템플릿 값을 씁니다.

```json
{
  "serviceId": "parking_service_01",
  "sensorParam": {"sensor1": {"range": 5}},
  "filterParam": {},
  "hyperParam": {"template": "cnn1d", "task": "classification", "epochs": 40, "lr": 0.001}
}
```

### 학습 결과

```json
{
  "serviceId": "parking_service_01",
  "sensorId": "sensor1",
  "parameterId": "83707f9d",
  "task": "classification",
  "template": "cnn1d",
  "training": {"epochs": 40, "batch_size": 16, "lr": 0.001, "optimizer": "adam"},
  "samples": {"train": 80, "test": 24},
  "metrics": {"train_loss": 0.0444, "test_loss": 0.1108, "accuracy": 0.9583},
  "classes": ["sawtooth", "sine", "square"]
}
```

---

## 설정

환경 변수로 설정합니다.

| 환경 변수 | 설명 | 기본값 |
|------|------|------|
| `MOBIUS_URL` | Mobius 주소 | `http://localhost:7579` |
| `MOBIUS_ORIGIN` | oneM2M 요청자(Origin) | `SMlPlatform` |
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka 주소 | `localhost:9092` |
| `KAFKA_REQUEST_TOPIC` | 학습 요청 토픽 | `notification.request.engine.ml` |
| `KAFKA_RESPONSE_TOPIC` | 완료 응답 토픽 | `notification.response.engine.ml` |
| `ML_TEMPLATE` | 엔진의 기본 모델 템플릿 | `mlp` |
| `ML_TASK` | 엔진의 기본 작업 | `classification` |
| `RESULT_CONTAINER` | 학습 결과 컨테이너 이름 | `result` |
| `DATAPLATFORM_NETWORK` | (Docker Compose) 데이터 플랫폼의 Docker 네트워크 이름 | `aiot-dataplatform_default` |

Docker Compose 에서는 `MOBIUS_URL` 이 `http://mobius:7579`, `KAFKA_BOOTSTRAP_SERVERS` 가 `kafka:19092` 로 기본 설정됩니다.

---

## 디렉터리 구조

```
MlPlatform/
├── mlplatform/
│   ├── mobius.py          # Mobius(oneM2M) HTTP 인터페이스
│   ├── dataset.py         # contentInstance → 학습·평가 데이터셋
│   ├── model.py           # 모델 템플릿 → 신경망 모델
│   ├── trainer.py         # 학습·성능 평가
│   └── templates/         # 모델 템플릿 (mlp.json, cnn1d.json)
├── train.py               # 학습 실행 (CLI)
├── engine.py              # 데이터 플랫폼 연동 학습 엔진 (Kafka)
├── examples/
│   ├── run_with_dataplatform.py   # 데이터 플랫폼 연동 예제
│   └── upload_sample_data.py      # 예제 학습 데이터 업로드
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## 버전

현재 버전은 **v1.0** 입니다.

| 버전 | 주요 내용 |
|------|------|
| v0.1 | Mobius 데이터 로더, 모델 템플릿(MLP·1D-CNN) 기반 모델 구성 |
| v0.4 | Mobius 학습 데이터 기반 모델 학습·성능 평가(분류·회귀) |
| v0.71 | 데이터 플랫폼 연동 학습 엔진(Kafka 학습 요청 수신, 학습 결과 Mobius 저장) |
| v1.0 | Docker Compose 실행 환경, 데이터 플랫폼 연동 예제, 연동 구조도 |

---

## 라이선스

본 프로젝트는 MIT 라이선스를 따릅니다. [LICENSE](LICENSE) 파일을 참조하세요.

---

## 참고 자료

- [IoTOcean 오픈소스 - AIoT Data Platform](https://developers.iotocean.org/opensource/aiot-data-platform)
- [Mobius IoT Platform](https://github.com/IoTKETI/Mobius)
- [oneM2M 표준](http://www.onem2m.org/)
- [PyTorch](https://pytorch.org/)
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
