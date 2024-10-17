import torch
import joblib
import pandas as pd
import joblib
import sqlalchemy
import numpy as np

from omegaconf import DictConfig, OmegaConf
from sqlalchemy import create_engine, text
from utils_dl import load_model
from model.load_model import get_estimator
from utils import get_index_of_matching_substring, get_multiColName_from_sinlgeCol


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


def run_step1_allPort_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
) -> None:
    """
    DB에서 받은 자료로 전처리
    항별로 pred_infer결과 (총해수위 예측값 반환)
    """
    err_log = []
    cfg.meta_path = f"{cfg.root_dir}/HTY_deploy/save/meta"

    # Analyze test results for each site
    for station in cfg.stations:
        if cfg.run_DL_MM:
            ds_tr = joblib.load(f"models/DL/{station}/MM/data_providers_cv1.h5")[
                "dataset_tr"
            ]
        else:
            ds_tr = joblib.load(f"models/DL/{station}/data_providers_cv1.h5")[
                "dataset_tr"
            ]
        df_x = joblib.load(f"{cfg.meta_path}/{cfg.str_date_ymdhm}/{station}_dl.pkl")

        if cfg.run_DL_MM:
            cfg_model = OmegaConf.load(f"models/DL/{station}/MM/used_params.yaml")
        else:
            cfg_model = OmegaConf.load(f"models/DL/{station}/used_params.yaml")

        # TODO check outlier by residual

        # scale
        df_x_dummy = pd.DataFrame(columns=ds_tr.scaler.feature_names_in_)
        used_indices = []
        for i, col in enumerate(df_x_dummy.columns):
            if "solar" in col or "wp" in col:
                continue
            df_x_dummy[col] = df_x[df_x.columns[len(used_indices)]]
            used_indices.append(i)

        assert len(used_indices) == len(df_x.columns), "not all columns are used!"

        # TODO: ML모델은 0으로 바꾸면 성능 안좋아졌으나
        # DL모델은 -99면 값이 미쳐날뜀. 그래서 적당히 out of range가 아니게 해줘야함
        # 즉 sample별 range가 맞도록 눈칫껏 값을 줘야하는거지.
        # FIXME 나중에 linear보간 좀 하다가 안되는 것들은 scaler.mean_으로 채우도록
        # 로직을 정교하게 바꿀 필요가 있음
        df_x_dummy_origin = df_x_dummy.copy(
            deep=True
        )  # FIXME: 또 어떤 값이 비상식적으로 들어오는지 예외처리 추가하기
        if not cfg.run_DL_MM:
            for col in df_x_dummy.columns:
                if df_x_dummy[col].isna().sum() > 0:
                    if df_x_dummy[col].isna().sum() == len(df_x_dummy):
                        mean = ds_tr.scaler.mean_[
                            list(ds_tr.scaler.feature_names_in_).index(col)
                        ]
                        # 사실 0으로 채운다는건 말이 안되는 것임.
                        # 기압이 0이라는건 전세계가 진공이 되어 멸망하는 시나리오임.
                    else:
                        mean = np.nanmean(df_x_dummy[col].values)
                    df_x_dummy[col] = df_x_dummy[col].fillna(mean)
            df_x_dummy_unscaled = df_x_dummy.copy(deep=True)
        df_x_dummy[:] = ds_tr.scaler.transform(df_x_dummy.values)

        # scale한 뒤에 실제 쓰는것들 선택
        df_x_scaled = df_x_dummy[df_x_dummy.columns[used_indices]]
        df_x_scaled.columns = df_x.columns

        # add lagging
        col_select = get_index_of_matching_substring(
            ["wp", "solar", "typhoon"], df_x_scaled.columns  # FIXME hard coding
        )
        df_x_scaled_lag = df_x_scaled.drop(columns=df_x_scaled.columns[col_select])
        df_x_scaled_nolag = df_x_scaled.drop(
            columns=df_x_scaled.columns.drop(df_x_scaled.columns[col_select])
        )

        idx_original = df_x_scaled.index.copy()
        x_lag = pd.concat(
            [
                df_x_scaled_lag.shift(
                    periods=lag, freq=cfg_model.time_interval
                ).add_suffix(f"_lag{lag:02d}")
                for lag in range(cfg_model.seq_len - 1, -1, -1)
            ],  # 양수 shift는 현재 자료를 미래로 보냄 (미래 입장에서 과거 자료를 가지게 되므로 lagging임)
            axis=1,  # column이 늘어남
        ).loc[idx_original]
        x_lag.columns = get_multiColName_from_sinlgeCol(x_lag.columns)

        # no_lag 데이터는 따로 dl model path를 따지 않고, 모든 lagging 시간에 동일하게 넣음
        x_nolag = pd.concat(
            [
                df_x_scaled_nolag.add_suffix(f"_lag{lag:02d}")
                for lag in range(cfg_model.seq_len - 1, -1, -1)
            ],  # 양수 shift는 현재 자료를 미래로 보냄 (미래 입장에서 과거 자료를 가지게 되므로 lagging임)
            axis=1,  # column이 늘어남
        )
        x_nolag.columns = get_multiColName_from_sinlgeCol(x_nolag.columns)

        x_lag = pd.concat([x_lag, x_nolag], axis=1)

        # 추후 inverse_scale등 작업 쉽게하려고 column 순서 바로잡기
        x_lag_columnReordered = x_lag[df_x_scaled.columns]

        # remove nan
        drop_mask = x_lag_columnReordered.isna().any(axis=1)
        x_nonan_2d = x_lag_columnReordered.iloc[np.flatnonzero(~drop_mask)]
        assert x_nonan_2d.isna().sum().sum() == 0, "X has nan!"

        xarray = x_nonan_2d.stack(dropna=False).to_xarray().to_array()
        X_obs_3d = np.transpose(xarray.values, [1, 2, 0])
        X_obs_3d = X_obs_3d.astype(np.float32)
        X_obs_3d = X_obs_3d[:, ::-1, :]  # 뒤집어줘야 시간순서 맞음!!
        cols_3d = list(xarray._indexes["variable"].to_pandas_index())

        assert (
            X_obs_3d.ndim == 3
            and X_obs_3d.shape[2] == len(cols_3d)
            and X_obs_3d.shape[1] == cfg_model.seq_len
        ), "X_obs_3d shape is wrong!"

        input_x = X_obs_3d.astype(np.float32)

        # prepare model parameters
        hparams = {}
        hparams.update(cfg_model.default_params)
        hparams.update(cfg_model.fixed_params)
        hparams.update(
            {"device": torch.device("cuda" if torch.cuda.is_available() else "cpu")}
        )

        cfg_model.enc_in = ds_tr.x.shape[-1]
        cfg_model.dec_in = ds_tr.x.shape[-1]
        hparams["enc_in"] = cfg_model.enc_in
        hparams["dec_in"] = cfg_model.dec_in

        # load model
        model = get_estimator(cfg_model, hparams)

        if cfg.run_DL_MM:
            model, lr, epoch = load_model(
                model, f"models/DL/{station}/MM/best_model_allSite.pt"
            )
        else:
            model, lr, epoch = load_model(
                model, f"models/DL/{station}/best_model_allSite.pt"
            )
        model = model.to(hparams["device"])

        # inference
        model.eval()
        with torch.no_grad():
            if cfg.run_DL_MM:
                pairs = ~np.isnan(input_x).any(axis=0)
                input_x[:, ~pairs] = 0
                accessories = {"pairs": pairs}
            else:
                accessories = None

            infer = model(
                torch.tensor(input_x).to(hparams["device"]), accessory=accessories
            )

        # print(f"date: {cfg.str_date_ymdhm}, infer: {infer}")

        # 입력자료 원본 복원
        # selec feature of interest
        infer_dummy = torch.zeros((len(infer), cfg_model.pred_len, ds_tr.df.shape[1]))
        infer_dummy[0, :, used_indices] = infer
        infer_rescaled = ds_tr.inverse_transform(infer_dummy)[..., used_indices]

        infer_residual = infer_rescaled[0, :, -1]  # B x T x C

        # residual to tide value
        df_astro = joblib.load(f"save/meta/{cfg.str_date_ymdhm}/astro_{station}_dl.pkl")
        assert len(infer_residual) == len(
            df_astro
        ), "infer_residual and df_astro length is different"
        twh = infer_residual + df_astro["khoa_tide_astro"].values
        df_TWH = pd.DataFrame(twh, columns=["TWH"], index=df_astro["timestamp"])
        df_TWH = df_TWH.round(2)

        # save
        df_TWH.reset_index(inplace=True)
        df_TWH.to_csv(
            f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdhm}/{station}_24pred_TWH_dl.csv"
        )

        obs_post_id = cfg.data_resources[station]["tide_station"]
        data_twh = [
            [obs_post_id, "TWH", df_TWH["TWH"][i], df_TWH["timestamp"][i]]
            for i in range(cfg_model.pred_len)
        ]
        df_twh = pd.DataFrame(
            data=data_twh,
            columns=["obs_post_id", "item_code", "value", "timestamp"],
        )

        # outputDB에 저장 ======================================================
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

    return err_log
