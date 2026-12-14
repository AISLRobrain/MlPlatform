"""oneM2M IoT 플랫폼(KETI Mobius) HTTP 인터페이스.

AIoT 데이터 플랫폼이 Mobius 에 저장한 학습·평가 데이터(contentInstance)를 읽고,
학습 결과를 다시 Mobius 리소스로 기록한다.
"""
import os
import uuid
from urllib.parse import urlparse

import requests

MOBIUS_URL = os.getenv('MOBIUS_URL', 'http://localhost:7579')
MOBIUS_ORIGIN = os.getenv('MOBIUS_ORIGIN', 'SMlPlatform')

AE, CONTAINER, CONTENT_INSTANCE = 2, 3, 4
PAGE_SIZE = 500


class MobiusClient:
    def __init__(self, base_url=MOBIUS_URL, origin=MOBIUS_ORIGIN, timeout=10):
        self.base_url = base_url.rstrip('/')
        self.origin = origin
        self.timeout = timeout

    def url(self, path):
        """리소스 경로(/Mobius/...) 또는 전체 주소를 이 클라이언트의 Mobius 주소로 바꾼다."""
        return self.base_url + urlparse(path).path.rstrip('/')

    def _headers(self, resource_type=None, origin=None):
        headers = {'Accept': 'application/json', 'X-M2M-RI': str(uuid.uuid4()), 'X-M2M-Origin': origin or self.origin}
        if resource_type is not None:
            headers['Content-Type'] = f'application/json; ty={resource_type}'
        return headers

    def get_content_instances(self, path):
        """컨테이너에 저장된 contentInstance 를 생성 시각 순으로 모두 가져온다."""
        instances, offset = [], 0
        while True:
            response = requests.get(self.url(path), headers=self._headers(), timeout=self.timeout,
                                    params={'rcn': 4, 'ty': CONTENT_INSTANCE, 'lim': PAGE_SIZE, 'ofst': offset})
            response.raise_for_status()
            page = response.json().get('m2m:rsp', {}).get('m2m:cin', [])
            instances += page

            # 결과가 잘리면(X-M2M-CTS) 다음 오프셋(X-M2M-CTO)부터 이어서 조회한다.
            next_offset = response.headers.get('X-M2M-CTO')
            if not page or response.headers.get('X-M2M-CTS') is None or next_offset is None:
                break
            offset = int(next_offset)
        return sorted(instances, key=lambda instance: instance.get('ct', ''))

    def discover(self, path, resource_type):
        """하위 리소스 가운데 지정한 타입의 리소스 경로 목록을 가져온다."""
        response = requests.get(self.url(path), headers=self._headers(), timeout=self.timeout,
                                params={'fu': 1, 'ty': resource_type})
        response.raise_for_status()
        return ['/' + uri for uri in response.json().get('m2m:uril', [])]

    def create(self, parent_path, resource_type, body, origin=None):
        """리소스를 생성한다. 같은 이름의 리소스가 이미 있으면(409) 그대로 사용한다."""
        response = requests.post(self.url(parent_path), json=body, headers=self._headers(resource_type, origin),
                                 timeout=self.timeout)
        if response.status_code != 409:
            response.raise_for_status()

    def create_application(self, cse_path, name):
        # Mobius 는 요청자(Origin)를 AE-ID 로 쓰므로 AE 마다 다른 Origin 으로 등록한다.
        self.create(cse_path, AE, {'m2m:ae': {'rn': name, 'api': '0.2.481.2.0001.001.000111', 'rr': True}},
                    origin=f'S{name}')

    def create_container(self, parent_path, name):
        self.create(parent_path, CONTAINER, {'m2m:cnt': {'rn': name}})

    def create_content_instance(self, container_path, content):
        self.create(container_path, CONTENT_INSTANCE, {'m2m:cin': {'con': content}})
