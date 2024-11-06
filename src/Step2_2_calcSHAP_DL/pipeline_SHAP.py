import os
import sys
import shap
import torch
import pandas as pd
import joblib
import numpy as np
import time

sys.path.append(os.path.dirname(os.path.abspath(os.path.dirname(__file__))))
from torch.utils.data import DataLoader
from omegaconf import DictConfig, OmegaConf
from model.load_model import get_estimator


def load_model(model, file_name):
    if not os.path.exists(file_name):
        print(f"{file_name} do not exist!!! We cannot load that model\n\n")
        return

    with open(file_name, "rb") as f:
        checkpoint = torch.load(f, map_location=lambda storage, loc: storage)
        print("This model was trained for {} epochs".format(checkpoint["epoch"]))
        model.load_state_dict(checkpoint["model"])
        epoch = checkpoint["epoch"]
        lr = checkpoint["lr"]
        print("loaded the model...", file_name, "now lr:", lr, "now epoch:", epoch)
    return model, lr, epoch


# Define the three sites
sites = [
    "Incheon",
    "Janghang",
    "Tongyeong",
]
# os.environ["CUDA_VISIBLE_DEVICES"] = '3'
device = "cpu"  # torch.device("cuda" if torch.cuda.is_available() else "cpu")

# Analyze test results for each site
for site in sites:
    tic = time.time()

    log_path = f"models/DL/{site}"

    # load configs
    cfg = OmegaConf.load(f"{log_path}/used_params.yaml")

    hparams = {}
    hparams.update(cfg.default_params)
    hparams.update(cfg.fixed_params)
    hparams.update({"device": device})
    hparams["enc_in"] = cfg.enc_in
    hparams["dec_in"] = cfg.dec_in

    # load model
    model = get_estimator(cfg, hparams)
    model, lr, epoch = load_model(model, f"{log_path}/best_model_allSite.pt")
    model = model.to(hparams["device"])

    # load dataset and dataloader
    _data = joblib.load(f"{log_path}/data_providers_cv1.h5")
    dataset_te = _data["dataset_te"]
    dataloader_te = _data["dataloader_te"]

    # TODO: FIXME: deploy할 때를 대비해서 코드 수정해야함.
    # 서버에서는 test자료지만 과거자료라서 ...
    # background data를 어떤걸로 넣어줄 지 고민해야함.
    # testset에서 몇 개르 떼올지 ?


    # Create a DeepExplainer object
    input_x_te = dataset_te.x[: len(df_obsInfer_testSet)]
    input_x_te = torch.from_numpy(input_x_te).to(device).float()

    # https://shap.readthedocs.io/en/latest/generated/shap.DeepExplainer.html

    explainer = shap.DeepExplainer(model, input_x_te[:100])  # 배경데이터

    # 배경데이터는 실제 모델이 학습한 데이터 샘플을 쓴다는군. 몇개를 넣는게 좋은가?
    # The variance of the expectation estimates scale by roughly 1/sqrt(N)
    # for N background data samples. So 100 samples will give a good estimate,
    # and 1000 samples a very good estimate of the expected values.

    # FIXME: model output이 flatten, dense를 적용한한 결과같음 그러니까 patch block들만 뽑은듯?
    # 모델 끝까지 적용하도록 코드수정하기!!!

    shap_values = explainer.shap_values(
        input_x_te[100].unsqueeze(dim=0),
        check_additivity=False,
    )  # Num_input_x, lagging, num_feature, pred_hours

    shap_values[0][..., 0]
    shap_values[0][..., 1]
    # TODO lagging시간별로 중요도가 있는데 이를 그냥 평균내는게 의미가 있나?
    # 일단 작년에도 그냥 평균냈으니 합쳐버리자.

    shap_values.shape  # 1, 49, 21, 24

    # get unique feature names
    _feature_unique = list(set([name.split("-")[0] for name in dataset_te.df.columns]))
    feature_unique = []
    for item in _feature_unique:
        if "typhoon" in item:
            feature_unique.append("typhoon")
            continue

        if item[-1] == "1" or item[-1] == "2":
            feature_unique.append(item[:-1])
        else:
            feature_unique.append(item)
    feature_unique = list(set(feature_unique))

    shap_df = pd.DataFrame(columns=[f"{i}h" for i in range(1, 25)])
    for feat in feature_unique:
        cols = [i for i, col in enumerate(dataset_te.df.columns) if feat in col]
        impact_feat_avg = shap_values[..., cols, :].mean(axis=(1, 2))
        shap_df.loc[feat, :] = np.abs(impact_feat_avg.squeeze())

    # 시간별 모든특징 중요도 백분위화!!
    for col in shap_df.columns:
        shap_df[col] = shap_df[col] / shap_df[col].sum() * 100

    # TODO: 근데 천문조 예측값은 그대로 넣고 residual 내에서만 백분위 나누어야함

    # Print the SHAP values
    print(shap_df)
    toc = time.time()
    print(f"Time taken: {toc - tic:.2f} s")
    # TODO:FIXME:
    # 22.19초 gpu 사용해서 100샘플을 init으로 주고 1개 샘플씩 봤음
    # 238.09초 cpu 사용해서 100샘플을 init으로 주고 1개 샘플씩 봤음 (10배!!!)
    # 13개 지점 shap value 추출에 52분 걸림 : 최적화 우얘하면 좋을까 ...
    # background sample을 100개에서 10개로 줄여야하나 ...
