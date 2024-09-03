import os
import torch
import joblib
import pandas as pd
import pathlib
import datetime
import joblib

from omegaconf import DictConfig, OmegaConf
from sqlalchemy import create_engine, text
from utils_dl import load_model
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


def run_step1_allPort_DL(cfg: OmegaConf) -> None:
    """
    base configure 설정
    항별로 pred_infer결과 (총해수위 예측값 반환)

    
    TODO: dataloader 정보를 바탕으로 column을 꾸미는 방법
    TODO: 이후에 dataloader의 메타정보랑 일치하는지 assert를 해야함 없는 정보는 0이나 -99로 채우기.
    """
    cfg.meta_path = f"{cfg.root_dir}/HTY_deploy/save/meta"

    # Analyze test results for each site
    for station in cfg.stations:

        # load configs and dataloaders
        cfg_model = OmegaConf.load(f"models/DL/{station}/used_params.yaml")
        dataset_tr = joblib.load(f"models/DL/{station}/data_providers_cv1.h5")["dataset_tr"]

        # TODO 모델관련 튜닝 파라미터 업데이트할게 없으니깐 비워둠.
        hparams = {}
        hparams.update(cfg_model.default_params)
        hparams.update(cfg_model.fixed_params)
        hparams.update(
            {"device": torch.device("cuda" if torch.cuda.is_available() else "cpu")}
        )

        cfg_model.enc_in = dataset_tr.x.shape[-1]
        cfg_model.dec_in = dataset_tr.x.shape[-1]
        hparams["enc_in"] = cfg_model.enc_in
        hparams["dec_in"] = cfg_model.dec_in

        # load model
        model = get_estimator(cfg_model, hparams)
        model, lr, epoch = load_model(model, f"models/DL/{station}/best_model_allSite.pt")
        model = model.to(hparams["device"])

        # load dataset and dataloader
        # FIXME: DL에서는 48시간 자료 끌고오므로, 상당히 많은 자료를 db에 저장해야함.
        
        
        # TODO:FIXME: ML과 DL의 입력자료 처리방식이 전혀 다르므로 ...
        # 이를 일일히 변경해줘야하는데 어떻게해야할지 ...
        # 시간순으로 dataframe을 쌓아서, dataloader로 넘겨줄까? : 흠 ...
        # 아니면 load_from_db에서 읽은것들을 3d로 reshape할까 : 없는 자료나 더 필요한 자료가 없으려나? 

        X_origin = joblib.load(f"{cfg.meta_path}/{cfg.str_date_ymdh}/{station}.pkl")


        # TODO: do inference
        # get inference results without y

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

        # outputDB에 저장 ======================================================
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
        twh_path = f"{pathlib.Path(os.path.abspath('.'))}/save/meta/{now}/{cfg.station}_24pred_TWH.csv"
        # twh_path = f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdh}/{cfg.station}_24pred_TWH.csv"

        twh_fromAI = pd.read_csv(twh_path, index_col="timestamp")
        twh_fromAI.drop(columns=["Unnamed: 0"], inplace=True)
        twh = twh_fromAI.values.tolist()[0]

        st = cfg.tide_station_code[cfg.station]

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
