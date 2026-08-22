# 재현 범위

## 공개 checkout에서 확인할 수 있는 것

- 수요 점수 산정에 사용하는 변수 목록과 가중치 계산 방식
- 기존 쉼터의 280m 커버 판정 방식
- 추가 쉼터 수를 제약으로 둔 MCLP 모델
- 공개 파일·대용량 파일·일반적인 비밀 문자열 후보를 점검하는 절차

## 로컬 원본이 필요한 것

전체 분석을 실행하려면 다음 로컬 입력이 필요합니다.

- `data/격자별_데이터_통합.csv`
- `data/무더위쉼터_후보라벨링_열정리_최종.csv`
- 결과 해석을 위한 QGIS 레이어와 프로젝트 파일

이 자료들은 데이터 제공 조건, 재배포 범위, 제출 문서 보호를 위해 GitHub에 포함하지 않습니다.

## 로컬 실행

```powershell
python -m pip install -r requirements.txt
python src/mclp_analysis.py --district 해운대구 --facilities 23 --output data/local-results/해운대구_선정결과.csv
```

다른 파일 위치를 사용할 때에는 `--grid-data`, `--shelter-data` 옵션을 지정합니다. 결과 CSV는 지정한 `--output` 경로에 생성됩니다.
