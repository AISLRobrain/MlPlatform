# MlPlatform - Mobius 연동 AI 학습 플랫폼

oneM2M 표준 IoT 플랫폼(KETI Mobius)에 모인 센서 데이터로 AI 모델을 학습하고 평가하는 간단한 학습 플랫폼

> MlPlatform 은 IoTOcean 오픈소스에 등록된 [AIoT Data Platform](https://developers.iotocean.org/opensource/aiot-data-platform)과 함께 사용합니다.
> 데이터 플랫폼이 Mobius 에 수집한 학습 데이터를 그대로 읽어 학습하며, 두 플랫폼은 Mobius 리소스를 인터페이스로 연동됩니다.

## 목차
- [소개](#소개)
- [AIoT 데이터 플랫폼과의 연동](#aiot-데이터-플랫폼과의-연동)
- [빠른 시작](#빠른-시작)
- [학습 데이터 형식](#학습-데이터-형식)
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

---

## AIoT 데이터 플랫폼과의 연동

| 구분 | 인터페이스 | 내용 |
|------|------|------|
| 학습·평가 데이터 | Mobius `/{CSE}/{serviceId}/{sensorId}/train/{parameterId}`, `.../test/{parameterId}` | 데이터 플랫폼이 만든 컨테이너에 센서가 저장한 데이터를 읽음 |

데이터 플랫폼의 설치와 사용법은 [AIoT Data Platform](https://developers.iotocean.org/opensource/aiot-data-platform) 페이지를 참고하세요.

---

## 빠른 시작

Python 3.10 이상과 접속 가능한 Mobius 가 필요합니다.

```bash
git clone https://github.com/AISLRobrain/MlPlatform.git
cd MlPlatform
pip install -r requirements.txt
export MOBIUS_URL=http://localhost:7579

# 예제 학습 데이터(세 종류 파형)를 Mobius 에 저장
python examples/upload_sample_data.py --create \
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

## 설정

환경 변수로 설정합니다.

| 환경 변수 | 설명 | 기본값 |
|------|------|------|
| `MOBIUS_URL` | Mobius 주소 | `http://localhost:7579` |
| `MOBIUS_ORIGIN` | oneM2M 요청자(Origin) | `SMlPlatform` |

---

## 디렉터리 구조

```
MlPlatform/
├── mlplatform/
│   ├── mobius.py          # Mobius(oneM2M) HTTP 인터페이스
│   ├── dataset.py         # contentInstance → 학습·평가 데이터셋
├── examples/
│   └── upload_sample_data.py      # 예제 학습 데이터 업로드
└── requirements.txt
```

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
