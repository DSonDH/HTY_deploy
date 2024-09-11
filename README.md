from 23/12/15
written by Doo-Hwan Son, MinKi Chun

# 특화 해양 예보 총수위 예측 현업화 프로젝트
Total Wave Height prediction (time-series forecasting)
Do prediction using observation features (24 hours or 48 hours)
Generate SHAP values for each prediction time, and save the result to a DB and csv

# 사용법
## 1: 모듈설치 (인터넷이 가능해야함!)
VSCode 등 IDLE설치  
Miniconda 설치  

git clone https://github.com/UST21RND/HTY_deploy.git
conda remove --name hty --all
conda create -n hty python=3.9
conda activate hty
pip install -r requirements.txt

 - models.zip 설치 (고용량이므로 별도로 존재)
 - db 설치(pgadmin4)
 - db table 설정
 - db primary key 설정

## 2: 실행 (인터넷이 가능해야함!)
hty_deploy 폴더로 이동  
아래 명령어 실행
```python3
conda activate hty
python src/main.py 2024081209
```

## 3: 결과 확인
save\output에 저장되는 항 별 csv파일에 관측조위, 인공지능이 예측한 조위, 천문조가 저장됨


# project structure
1. conf 
configure for all works

2. save/log
log text files per each day will be here

3. save/meta
model outputs will be here (not final result. final result will be recored in some db)

4. models
trained models are here

5. src
all python source codes are here

# memo
 - 한 시간대 3개 지점 돌리는데 1분걸림. ML일때보다 시간 절반으로 줄어듬.

## TODO:
  - 복합재난에서 1분간격으로 ML모델 돌리도록 요청함.
    - api로 받은다음에 cfg.granularity 확인해서 원하는 만큼 잘라서 interpolation하도록 하기
    - db로 넣는것도 시간간격 맞춰서넣기 (고칠필요 없을지도?)


  - 적합한 값의 범위인지 확인하기
    - 지금은 nan이면 임의의 값 (-99나 0)으로 넣지만, 추가로 학습자료 range와 k-std만큼 벗어나는 값을 대체하여 DL의 입력값은 컨트롤하는게 안정적인 것 같다. -99로 대체하는것도 절댓값이 너무 커버려서 output이 이상하게나오기도 하는 것 같은데. 어떤 값으로 넣는게 좋을지 고민해봐야함. . .
    - 이는 -99라는 큰 값을 norm한다고 해도 상대적으로 큰 값이고 모델의 특성상 계속 feature vector에 영향을 줘서 결과가 이상하게 나온듯 ... ? ML모델이랑은 다르게
     
  - astro time index가 DL에서 1시간씩 밀려있는거같은데 확인!
  - DL모델 결과는 안밀려있는지, 같이 1시간씩 밀려있는거 아닌지 확인!

  - KeyError @ khoa_buoyNtide.py tongyeong 에러가 8월 거의 대부분 나는것같았음. 왜그런건지 확인 어떻게 할 수 있을까?
  - DL shap 구현
    - shap_rain 다시 집어넣기

(작년에 하다만거: 바다누리에서 가져오던 자료를 ocean db에서 가져와 인풋테이블 삽입하도록 수정  
(사내 ocean db에 샘플이 없어 쿼리, 소스코드 틀만 짜놓고 현업화시 에디터로 수정 필요함))
