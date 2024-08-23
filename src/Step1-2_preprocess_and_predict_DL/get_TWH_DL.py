import os
import torch
import joblib
import pandas as pd
import numpy as np
import pathlib
import datetime

from typing import Union
from omegaconf import DictConfig, OmegaConf
from sqlalchemy import create_engine, text
from .pipeline_inference import pipeline_inference
from utils import logger, convert_pred_hours
from utils_train import get_evaluation_results_with_y, load_model
from model.load_model import get_estimator

def select_and_inverseTransform(cfg, infer, gt, dataset):
    # many-to-one이지만 마지막 차원이 살아있음
    infer = infer[..., -1]

    # inverse transform
    gt_dummy = torch.zeros((len(gt), cfg.pred_len, cfg.fixed_params.enc_in))
    # FIXME dataloader_te.dataset.df.shape[1] 를 써야할수도 있음
    # cfg.fixed_params.enc_in은 output이 input에 모두 포함된다고 가정하고 쓴거거든...

    gt_dummy[..., -1] = infer
    infer_rescaled = dataset.inverse_transform(gt_dummy)[..., -1]

    # selec feature of interest
    y_te_dummy = torch.zeros((len(gt), cfg.pred_len, cfg.fixed_params.enc_in))
    # FIXME dataloader_te.dataset.df.shape[1] 를 써야할수도 있음
    y_te_dummy[..., -1] = gt
    gt_rescaled = dataset.inverse_transform(y_te_dummy)[..., -1]

    return infer_rescaled, gt_rescaled


def run_step1_allPort(cfg_base: OmegaConf) -> None:
    """
    base configure 설정
    항별로 pred_infer결과 (총해수위 예측값 반환)
    """
    
    
    # "Incheon", "Janghang", "Tongyeong" #FIXME:
    sites = ["Incheon", "Janghang", "Tongyeong"]

    # FIXME: experiment log name
    exp_name = "log_predict_end2end_patchTST_aug0.5_Pesincos_weightedLoss2_targetOfXY_48h"

    # Analyze test results for each site
    for site in sites:
        if not os.path.exists(f"./data/Step3/{exp_name}_Step3Meta_{site}.pkl"):
            _log_path = f"outputs/{exp_name}/{site}/allSite/range(1_24_1)/residual/patchtst_rgrs/multirun/"

            files = [
                config_file
                for config_file in Path(_log_path).glob(
                    "**/obs_infer_allCV_best_allSite.csv"
                )
            ]
            assert len(files) == 1, f"Multiple or no files found"

            log_path = files[0].parent

            # load configs
            cfg = OmegaConf.load(f"{log_path}/config_params.yaml")

            # TODO 모델관련 튜닝 파라미터 업데이트할게 없으니깐 비워둠.
            hparams = {}
            hparams.update(cfg.default_params)
            hparams.update(cfg.fixed_params)
            hparams.update(
                {"device": torch.device("cuda" if torch.cuda.is_available() else "cpu")}
            )

            # load model
            model = get_estimator(cfg, hparams)
            model, lr, epoch = load_model(model, f"{log_path}/best_model_allSite.pt")
            model = model.to(hparams["device"])

            # load dataset and dataloader
            _data = joblib.load(f"{log_path}/data_providers_cv1.h5")
            dataset_te = _data["dataset_te"]
            dataloader_te = _data["dataloader_te"]

            # testset results
            df_obsInfer_testSet = pd.read_csv(files[0], index_col="Unnamed: 0")
            df_obsInfer_testSet.index = pd.to_datetime(df_obsInfer_testSet.index)
            df_infer_te = df_obsInfer_testSet.filter(like="infer")
            df_gt_te = df_obsInfer_testSet.filter(like="obs")

            # 입력자료 원본 복원
            input_x_te = dataset_te.x[: len(df_obsInfer_testSet)]
            for i in range(input_x_te.shape[1]):
                input_x_te[:, i, :] = dataset_te.scaler.inverse_transform(
                    input_x_te[:, i, :]
                )
















        # outputDB에 저장
        # new_connection1 = (
        #     f"dbname={cfg.dbname} user={cfg.user} host={cfg.host} "
        #     + f"password={cfg.password} port={cfg.port}"
        # )
        alchemyEngine = create_engine(
            f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host}:{cfg.port}/{cfg.dbname}"
        )
        try:
            dbConnection = alchemyEngine.connect()
        except:
            logger("20240122", "main.py -> output DB connection failed!")

        # 날짜 설정
        now = cfg.str_date_ymdh
        tomorrow = datetime.datetime.strptime(now, "%Y%m%d%H") + datetime.timedelta(
            days=1
        )
        tomorrow = datetime.datetime.strftime(tomorrow, "%Y%m%d%H")

        # dummy data of TWH, SHAP
        index = pd.date_range(
            f"{now[:-2]} {now[8:]}0000",
            f"{tomorrow[:-2]} {tomorrow[8:]}0000",
            freq="1H",
        )
        index = index[:-1]
        index = index + pd.Timedelta(hours=1)
        twh_path = f"{pathlib.Path(os.path.abspath('.'))}/save/meta/{now}/{station}_24pred_TWH.csv"
        # twh_path = f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdh}/{cfg.station}_24pred_TWH.csv"

        twh_fromAI = pd.read_csv(twh_path, index_col="timestamp")
        twh_fromAI.drop(columns=["Unnamed: 0"], inplace=True)
        twh = twh_fromAI.values.tolist()[0]

        if station == "incheon":
            st = "DT_0001"
        elif station == "janghang":
            st = "DT_0024"
        elif station == "tongyeong":
            st = "DT_0014"

        data_twh = [[st, "TWH", twh[i], index[i]] for i in range(24)]
        df_twh = pd.DataFrame(
            index=index,
            data=data_twh,
            columns=["obs_post_id", "item_code", "value", "timestamp"],
        )
        # df_twh.to_sql("twh_outputs", dbConnection, if_exists="append", index=False)

        for index, row in df_twh.iterrows():
            upsert_query = text(
                f"""
                INSERT INTO twh_outputs (obs_post_id, item_code, value, timestamp)
                VALUES (:obs_post_id, :item_code, :value, :timestamp)
                ON CONFLICT (timestamp, obs_post_id, item_code)
                DO UPDATE SET value = EXCLUDED.value;
            """
            )

            dbConnection.execute(
                upsert_query,
                {
                    "timestamp": row["timestamp"],
                    "obs_post_id": row["obs_post_id"],
                    "item_code": row["item_code"],
                    "value": row["value"],
                },
            )
        dbConnection.commit()
