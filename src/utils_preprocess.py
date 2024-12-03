from typing import Tuple, Union, Optional, List, Generator, Dict, Any
import os
import joblib
import pandas as pd
import numpy as np
import torch
import scipy.interpolate

from torch import Tensor
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from pathlib import Path
from omegaconf import OmegaConf
from typing import List, Union
from sklearn.model_selection import StratifiedGroupKFold, KFold
from recorded_latlon import LAT_LON_DICT_tideObservatory
from recorded_dates import (
    # DATES_QC_RESIDUAL,
    get_target_times,
    get_target_times_dict,
    get_endOfMonth_and_fifteenthDayOfMonth,
)
from utils import (
    get_scaler_transformer,
    is_df_column_sorted_in_timeOrder,
    get_intersect_df_of_timeIndexSiteBoundary,
    is_equivalent_time_interval,
    get_multiColName_from_sinlgeCol,
    get_singleColName_from_multiCol,
    get_index_of_matching_substring,
)

pd.options.mode.copy_on_write = True

RENAMER_KMA = {
    "일시": "datetime",
    "풍속(m/s)": "ws",
    "현지기압(hPa)": "ap",
    "유의파고(m)": "wh",  # 단위 체크
    "파주기(sec)": "wp",
}

RENAMER_KHOA = {
    # "관측시간": "datetime",
    "풍속(m/s)": "ws",
    "기압(hPa)": "ap",
    "유의파고(MOSE.HF)(m)": "wh",
    "유의파주기(MOSE.HF)(sec)": "wp",
}


class Dataset_HTY_pred(Dataset):
    ...

    # TODO prediction할 때는 tr, val ,te나누거나 할 필요없이 간단한 연산만 수행하면 됨
    def __init__(): ...


class Dataset_HTY_trValTe(Dataset):
    """Dataset object class optimized for HTY project deep learning task!
    Args:
        cfg (OmegaConf): config file
        df (pd.DataFrame): input dataframe
        trValTe_idx (list): train, val, test index
        flag (str): train, val, test flag
        scaler_from_tr (object): scaler object from training set

    Procedure:
        1. split data into tr, val, te
        2. apply scaler
        3. apply lagging and future data
        4. remove nan
        5. make 3d data
    """

    def __init__(
        self,
        cfg: OmegaConf,
        df: pd.DataFrame,
        idx_TrValTe: list,
        flag: str = None,
        scaler_from_tr: object = None,
    ):
        """
        idx_TrValTe: index indicating one of train or val or test set
        """
        assert df.ndim == 2, "X_tr_obs dimension is retricted only 2d! not 3d!"
        assert flag is not None, "flag should be set!"

        self.cfg = cfg
        self.trValTe_idx = idx_TrValTe
        self.flag = flag

        # 순서주의!
        df = df.iloc[idx_TrValTe]
        self.df_TWH_predTide = df.loc[:, ["TWH", "predTide"]]

        df["residual"] = df["TWH"] - df["predTide"]
        self.df = df.drop(columns=["TWH", "predTide"])
        self.__check_outlier_by_residual()

        self.cols_3d = None

        self.transforms = None
        # scaler아니고 augmentation용 transformation
        if self.flag == "train" and self.cfg.do_augmentation:
            transform_train = [
                GaussianNoise(  # FIXME hardcoding
                    per_feature=False,
                    sigma=0.04,
                    where_to_apply="both",
                    p=self.cfg.aug_prob,
                ),
                MagnitudeWarping(
                    sigma=0.2,
                    n_knots=4,
                    where_to_apply="both",
                    p=self.cfg.aug_prob,
                ),
                WindowWarping(
                    window_ratio=0.2,
                    scales=(0.25, 1.0),
                    where_to_apply="both",
                    p=self.cfg.aug_prob,
                ),
            ]
            self.transforms = transform_train

        # get class weight only from training set
        if self.flag == "train":
            self.class_weight = self.__calc_class_weight(self.df)
        else:
            self.class_weight = None

        # get scaler from only from the training set
        if self.flag == "train":
            self.__set_scaler()
        else:
            assert scaler_from_tr is not None, "scaler should be set in train flag!"
            self.scaler = scaler_from_tr
        self.__apply_scaler()

        self.__set_lag_future_data()

        self.__remove_nan()

        # ================ 미리 3d reshape하는게 성능상 좋음 ================
        # nan은 이미 제거했으므로 바로 진행
        X_obs_2d = self.x
        xarray = X_obs_2d.stack(dropna=False).to_xarray().to_array()
        X_obs_3d = np.transpose(xarray.values, [1, 2, 0])
        X_obs_3d = X_obs_3d[:, ::-1, :]  # 뒤집어줘야 시간순서 맞음!!
        cols_3d = list(xarray._indexes["variable"].to_pandas_index())
        X_obs_3d = X_obs_3d.squeeze()

        self.time_indices_final = X_obs_2d.index

        targetTime_whole = []
        if "Y" in self.cfg.target_to_XorY:
            _targetTimes = get_target_times(cfg)
            targets1 = []
            for item in _targetTimes:
                _time = [
                    item - pd.Timedelta(hours=i)
                    for i in range(1, self.cfg.pred_len + 1)
                ]
                targets1.extend(_time)
            targets1 = sorted(list(set(targets1)))

            _bool = pd.DatetimeIndex(targets1).isin(
                self.time_indices_final
            )  # 학습데이터에 있는 시간인지
            targets1 = [item for i, item in enumerate(targets1) if _bool[i]]
            targetTime_whole.extend(targets1)

        if "X" in self.cfg.target_to_XorY:
            # y가 target인걸 못살리는 코드임
            targetTimes2 = get_target_times(cfg)
            testYear = int(cfg.cv_periods[cfg.cv_idx - 1][0].split("-")[0])
            targetTimes2 = [item for item in targetTimes2 if item.year != testYear]
            targetTime_whole.extend(targetTimes2)

        targetTime_whole = list(set(targetTime_whole))
        self.is_targetTime = self.time_indices_final.isin(targetTime_whole)

        # 대조기 : 그믐ㆍ보름으로부터 2~4일간  (약 15일을 주기로)
        # 4일까지 기간을 range 잡고 매년 가시화해서 residual 튀는거랑 얼마나 일치하는지
        dict_springTide = get_endOfMonth_and_fifteenthDayOfMonth(
            date_start="2013-01-01 00:00", date_last="2024-12-31 23:59"
        )
        dates_springTide = dict_springTide["EoM"]
        dates_springTide.extend(dict_springTide["fifteenthDoLM"])

        merged_springTide = []
        for date in dates_springTide:
            end_date = pd.to_datetime(date) + pd.Timedelta(days=5)
            merged_springTide.extend(pd.date_range(date, end_date, freq="H"))
        merged_springTide = sorted(list(set(merged_springTide)))
        time_indices_springTide = pd.DatetimeIndex(merged_springTide)
        self.is_springTide = self.time_indices_final.isin(time_indices_springTide)

        """
        # residual 시계열이랑 주요시기 함께 가시화
        targetTime_dict = get_target_times_dict(cfg)

        import matplotlib.pyplot as plt

        plt.figure(figsize=(20, 10))
        plt.plot(self.time_indices_final, self.class_weight, label="class_weight")
        plt.plot(
            self.time_indices_final,
            self.time_indices_final.isin(targetTime_dict["TYPHOON"]),
            label="TYPHOON",
        )
        plt.plot(
            self.time_indices_final,
            self.time_indices_final.isin(targetTime_dict["METEO"]),
            label="METEO",
        )
        plt.plot(
            self.time_indices_final,
            self.time_indices_final.isin(targetTime_dict["TOHT"]),
            label="TOHT",
        )
        plt.plot(
            self.time_indices_final,
            self.is_springTide,
            label="SpringTide",
        )

        # plt.plot(self.time_indices_final, self.is_targetTime)
        plt.legend(fontsize=10)
        plt.savefig(f"class_weight_targetTime_{cfg.station}.png")
        plt.close()
        """

        if self.flag == "train":
            # class_weight를 target이면, non-target / target 비율만큼 준다.
            magnitude = (
                (len(self.time_indices_final) - self.is_targetTime.sum())
                / (self.is_targetTime.sum())
            ) * self.cfg.class_weight_regulator
            print(f"magnitude : {magnitude}")

            if not cfg.give_weight_by.weight_style == "noWeight":
                # residual높은거에 가중치 적용됬는데, target이면 배로 가중치 먹음
                mask = self.class_weight > 1
                mask = mask & self.is_targetTime
                self.class_weight[mask] *= magnitude
            
            if self.cfg.give_weight_by.weight_to_springTide:
                # springTide이면서 residual높으면 더 가중치!
                mask = self.class_weight > 1
                mask = mask & self.is_springTide
                self.class_weight[mask] += magnitude

                # springTide이면서 targetTime이면서 residual높으면 더더 가중치!
                mask_ultamite = mask & self.is_targetTime
                self.class_weight[mask_ultamite] += magnitude

        if self.cfg.is_diff_residual:
            # self.y become y_diff
            # if should be recovered using recover_diff_residual()
            # which is using self.diff_base
            self.__make_diff_residual()

        # 마무리: dataset에 쓸만한 property들 저장
        if isinstance(self.x, pd.DataFrame):
            self.cols_3d = cols_3d
            self.x = X_obs_3d.astype(np.float32)
            # self.columns_xlag = self.x.columns
            # self.x = self.x.values.astype(np.float32)

        if isinstance(self.y, pd.DataFrame):
            self.columns_ylag = self.y.columns
            self.y = self.y.values.astype(np.float32)

    def __check_outlier_by_residual(self):
        df = self.df
        idx_outlier = []

        if self.cfg.do_codeBasedQC:
            # residual 값 자체가 이상한 경우
            criteria = df["residual"].abs() > 2 * self.cfg.residual_outlier_threshold
            idx_outlier = list(df.index[criteria])

            # residual 값 변화가 이상한 경우
            idx_outlier.extend(
                df.residual[
                    np.abs(df.residual.diff().values)
                    > self.cfg.residual_outlier_threshold
                ].index
            )

        # # 이상한 시기를 사람이 지정해준 경우
        # mask2 = DATES_QC_RESIDUAL[self.cfg.station]
        # idx_outlier.extend(pd.to_datetime(mask2))

        self.outlier_value_based = idx_outlier

        # residual은 미리 nan으로 변환해서 scaler구할 때 정상적인 범위만 선택하도록 함
        # idx_outlier에 해당하는 모든 feature를 nan으로 바꾸는것은 나중에 진행함.
        idx_outlier_tmp = self.df.index.intersection(idx_outlier)
        self.df.loc[idx_outlier_tmp] = np.nan

    def __calc_class_weight(self, df: pd.DataFrame):
        """
        weight의 의미가 ml, dl 다름
            ml : tree 분기에 class weight를 주는 의미. label 0인 개체 weight 덜주기
                (간접적으로 1가중치 주는것임)
            dl :
                1. 클래스 별 loss weight: 1을 틀리면 cost팍팍주기 (hparam으로 조절)
                2. 클래스 1인 개체 더 많이 뽑기 : WeightedRandomSampler로
                항 별로 정해질 값으로 조절됨
                즉, ml보다 class imbalance 두배로 신경쓰긴 함. 오버피팅 조심할것!
        """
        assert self.cfg.give_weight_by.weight_style in [
            "function",
            "constant",
            "noWeight",
        ], "weight style is given wrong!"
        # FIXME: 하드코딩: residual만을 대상으로 코딩함.
        # 미래 24시간의 residual 최댓값을 가중치 대상으로 삼음!
        df = df.filter(like="residual")
        df_target_value = pd.concat(
            [
                df.shift(periods=-int(pred), freq=self.cfg.time_interval).add_suffix(
                    f"_future{int(pred):02d}"
                )
                for pred in self.cfg.infer_hour_decoded
            ],
            axis=1,  # column이 늘어남
        )
        df_target_value = df_target_value.fillna(0).abs()
        target_value = np.nanmax(df_target_value.values, axis=1)

        # give less weight in y==0 samples
        class_weight = np.ones_like(df_target_value.iloc[:, 0])

        threshold = self.cfg.give_weight_by.thresh_dict[self.cfg.infer_feature]
        if self.cfg.give_weight_by.weight_style == "function":
            value = np.clip(target_value - threshold, 0, None)
            class_weight = value + 1
            # class_weight = (
            #     value + 1 / self.cfg.give_weight_by.weight
            # ) * self.cfg.give_weight_by.weight
            # class_weight = class_weight.clip(
            #     1, self.cfg.give_weight_by.weight
            # ).squeeze()

        elif self.cfg.give_weight_by.weight_style == "constant":
            mask = target_value > threshold
            class_weight[mask] = self.cfg.give_weight_by.weight

        elif self.cfg.give_weight_by.weight_style == "noWeight":
            pass

        return class_weight

    def get_class_weight(self) -> np.ndarray:
        return self.class_weight

    def __set_scaler(self):
        """get scaler using df_train"""
        assert self.flag == "train", "scaler should be set only in train flag!"
        scaler = get_scaler_transformer(self.cfg.scaler_type)

        # 240701일 수정내역: nan있어도 scaler적용됨. self.outlier_value_based를
        # 미리 nan처리해서 outlier없이 scaler를 만드는게 상식적임!
        # before: residual의 mean, var : [2.627, 323.3]
        # after:  residual의 mean, var : [2.616, 277.05]
        scaler.fit(self.df)
        self.scaler = scaler

    def __apply_scaler(self):
        """apply scaler to the df of matching flag"""
        self.df = pd.DataFrame(
            self.scaler.transform(self.df),
            columns=self.df.columns,
            index=self.df.index,
        )

    def __set_lag_future_data(self):
        """get lagging and future data for each flag
        y feature는 residual만 있다고 가정함 (2023년 ML모델 호환은 아직 구현 안함)"""
        df = self.df
        x_lag, x_future = get_Xlag_Xfuture(self.cfg, df)
        TWH_future = get_TWHfuture(self.cfg, self.df_TWH_predTide)

        # outlier qc
        nan_mask = pd.Index(self.outlier_value_based).intersection(df.index)
        df.loc[nan_mask] = np.nan
        TWH_future.loc[nan_mask] = np.nan

        TWH_future.drop(columns="TWH_future00", inplace=True)
        # TODO 일단은 단일 예측변수만 지원하는 코딩을 했는데, 일반화 되야하면 어떡하지?
        # 그냥 단순히 many-to-many로 입력자료 그대로 예측하는 경우가 대부분일것 같음
        # 그렇다면 단순히 timeIndex만 잘 조정하면 됨
        y = x_future.filter(like=self.cfg.infer_features[0])

        if self.cfg.is_timeseries_forecast and not is_df_column_sorted_in_timeOrder(
            self.cfg, y, is_future=True
        ):
            y = y.iloc[:, ::-1]
            TWH_future = TWH_future.iloc[:, ::-1]

        assert len(x_lag) == len(y), "x_lag, y의 길이가 다름!"

        # 입력자료에서 빼내기
        for col in self.cfg.do_not_use_features:
            for _col in x_lag.columns:
                if col in _col[0]:
                    x_lag = x_lag.drop(columns=_col[0], level=0)  # multi-index이므로

        self.x = x_lag
        self.y = y
        self.TWH_future = TWH_future

    def __remove_nan(self):
        # remove nan
        # cfg옵션에 따라서 drop 하지 않게 추후 연구를 위한 설계해도 됨
        x = self.x
        y = self.y

        bool1 = x.isna().any(axis=1)
        bool2 = y.isna().any(axis=1)
        drop_mask = bool1 | bool2

        if self.class_weight is not None:
            self.class_weight = self.class_weight[np.flatnonzero(~drop_mask)]
        X_nonan = x.iloc[np.flatnonzero(~drop_mask)]
        y_nonan = y.iloc[np.flatnonzero(~drop_mask)]

        if self.cfg.check_obs_missing_ratio:
            print(f"missing ratio of X : {sum(drop_mask) / len(x) * 100 :.2f}")
            for col in x.columns:
                feat_tmp = x[col]
                missing_one_feat = feat_tmp.isna().sum().values[0] / len(feat_tmp) * 100
                print(f"missing ratio of {col} : {missing_one_feat :.2f}")

        # check nan
        if self.class_weight is not None:
            assert np.isnan(self.class_weight).sum() == 0, "class_weight has nan!"
        assert X_nonan.isna().sum().sum() == 0, "X has nan!"
        assert y_nonan.isna().sum().sum() == 0, "y has nan!"

        self.x = X_nonan
        self.y = y_nonan

    def __make_diff_residual(self):
        """nan값 걱정때문에 nan removal후에 처리함"""
        # x는 base는 필요없겠지만 .. 그럼 제일 과거 lag는 사라지게 됨.
        # ML모델때 처럼 y만 diff적용해보자.

        self.diff_base = pd.DataFrame(
            data=self.x["residual"]["lag00"].values,
            columns=["residual_future00"],
            index=self.y.index,
        )
        y_pad = pd.concat([self.diff_base, self.y], axis=1)
        y_diff = y_pad.diff(axis=1)
        self.y = y_diff.iloc[:, 1:]

    def recover_diff_residual(
        self, y_diff: Union[pd.DataFrame, np.ndarray]
    ) -> np.ndarray:
        assert y_diff is not None
        # tr / val / te 에서 drop_last로 인해 자료갯수가 짧아질 수 있으므로
        # 이를 대처하기위해 실시간으로 길이 찾아야함.
        # dataloader에 의한 shuffle false이고, 마지막것만 없어진다고 가정!
        diff_base = self.diff_base.values[: len(y_diff)]

        if isinstance(y_diff, np.ndarray):
            return diff_base + np.cumsum(y_diff, axis=1)
        return diff_base + y_diff.cumsum(axis=1).values

    def inverse_transform(self, data: torch.Tensor) -> np.ndarray:
        """scaler 및 diff recovery도 수행함!"""
        if isinstance(data, torch.Tensor):
            data = data.cpu().detach().numpy()
        elif isinstance(data, np.ndarray) or isinstance(data, pd.DataFrame):
            pass
        else:
            raise ValueError("data should be torch.Tensor or np.ndarray!")

        if data.ndim == 3:
            if self.cfg.is_diff_residual:
                idx_residual = self.cols_3d.index("residual")
                data[..., idx_residual] = self.recover_diff_residual(
                    data[..., idx_residual]
                )

            for i in range(data.shape[1]):
                data[:, i, :] = self.scaler.inverse_transform(data[:, i, :])
            return data
        else:
            if self.cfg.is_diff_residual:
                data = self.recover_diff_residual(data)
            return self.scaler.inverse_transform(data)

    # def __getitems__(self, idices):  # 이 함수는 indices 한번에 받는 함수임.

    def __getitem__(self, idx):
        accessory = {}
        # X_obs_2d = pd.DataFrame(
        #     np.expand_dims(self.x[idx], 0), columns=self.columns_xlag
        # )

        # # TODO 이 lagging이랑 nan처리하고 여기서 reshape하는 것은
        # # nan을 없애야하는 실험제약때문에 하는것임
        # # nan을 허용하는 딥러닝 실험이라면 일반 시계열예측 전처리처럼 간단하게 가능함
        # xarray = X_obs_2d.stack(dropna=False).to_xarray().to_array()
        # X_obs_3d = np.transpose(
        #     xarray.values,
        #     [1, 2, 0],
        # )
        # X_obs_3d = X_obs_3d[:, ::-1, :]  # 이거 뒤집어줘야 시간순서 맞음!!
        # cols_3d = list(xarray._indexes["variable"].to_pandas_index())

        # X_obs_3d = X_obs_3d.squeeze().copy()
        # # copy() 안하면 dataloader에서 에러띄움. 원본을 참조하고말고 이런 차이로 에러 뜨나봄.
        x = self.x[idx, ...]
        y = self.y[idx]

        if (
            self.flag == "train"
            and self.cfg.do_augmentation
            and self.cfg.aug_target
            and self.is_targetTime[idx]
        ):
            for transform in self.transforms:
                # 모든 데이터가 아닌, 일부데이터에만 랜덤으로 적용하고싶음.
                # vision에서 randomflip같은건 미리 확률을 init할 때 걸어두고,
                # 함수 내부에서 call 될때 결정함!
                x, y = transform.generate(x, y)

        return x, y, accessory, idx

    def __len__(self):
        return len(self.x)

    def recover_TWH(self, data):
        """TWH 원본 값으로 되돌리는 함수"""
        # FIXME data가 diff_recover, inv_scaler 둘 다 처리된 상태여야 함!
        # FIXME self.TWH_future가 diff, scaler 둘다 처리 안된건지 확인!
        assert False, "check something!"
        return data + self.TWH_future


def data_provider(
    cfg: OmegaConf,
    data_df: pd.DataFrame,
    idx_TrValTe: list,
    flag: str = None,
    scaler_from_tr: object = None,
):
    """input: cfg, data_df, train_idx, valid_idx, test_idx
    -> return dataset, data_loader"""
    assert flag is not None, "flag should be set! [train, val, test, pred]"

    if flag == "train":
        data_set = Dataset_HTY_trValTe(cfg, data_df, idx_TrValTe, flag)
        weight_for_sampler = data_set.get_class_weight()
        sampler = WeightedRandomSampler(
            weight_for_sampler, len(weight_for_sampler), replacement=True
        )
        data_loader = DataLoader(
            data_set,
            sampler=sampler,
            # 두번째 인자만큼 sampling을 해서 뽑힌 아이의 index를반환.
            batch_size=cfg.batch_size,
            # shuffle=True,  # 위에 sampler가 알아서 shuffle 해줌.
            drop_last=True,
            persistent_workers=True,  # 켜놔야 좀더 빠름
            pin_memory=True,  # 켜놔야 좀더 빠름
            num_workers=cfg.num_workers,
        )

    elif flag == "val":
        data_set = Dataset_HTY_trValTe(
            cfg, data_df, idx_TrValTe, flag, scaler_from_tr=scaler_from_tr
        )
        data_loader = DataLoader(
            data_set,
            sampler=None,
            batch_size=cfg.batch_size,
            shuffle=False,
            drop_last=True,
            persistent_workers=True,
            pin_memory=True,
            num_workers=cfg.num_workers,
        )

    elif flag == "test":
        data_set = Dataset_HTY_trValTe(
            cfg, data_df, idx_TrValTe, flag, scaler_from_tr=scaler_from_tr
        )
        data_loader = DataLoader(
            data_set,
            sampler=None,
            batch_size=1,
            shuffle=False,
            drop_last=False,
            persistent_workers=True,
            pin_memory=True,
            num_workers=cfg.num_workers,
        )
    else:
        data_set = None  # FIXME

    return data_set, data_loader


class GaussianNoise:
    """Apply noise to the input time series.
    Args:
        sigma ((float, float) or float): sigma range for noise.
            If var_limit is a single float, the range will be (0, var_limit).
            Default: (10.0, 50.0).
        mean (float): mean of the noise. Default: 0
        per_feature (bool): if set to True, noise will be sampled for each feature independently.
            Otherwise, the noise will be sampled once for all features. Default: True
    """

    def __init__(
        self,
        per_feature: bool = True,
        mean: float = 0,
        sigma: float = 1.0,
        where_to_apply: str = "both",  # "x", "y", "both",
        p: float = 0.5,
    ) -> None:
        assert where_to_apply in ["x", "y", "both"], "where_to_apply is wrong!"

        self.per_channel = per_feature
        self.mean = mean
        self.sigma = sigma
        self.where_to_apply = where_to_apply
        self.p = p

    def generate(self, X: Tensor, y: Optional[Tensor] = None) -> Tuple[Tensor, Tensor]:
        # probabilistic early exit

        if np.random.rand() > self.p:
            return X, y

        if self.where_to_apply in ["x", "both"]:
            if self.per_channel:
                gauss_x = np.random.normal(
                    self.mean, self.sigma, (X.shape[0], X.shape[1])
                )
            else:
                gauss_x = np.expand_dims(
                    np.random.normal(self.mean, self.sigma, (X.shape[0])), -1
                )
            X += gauss_x

        if self.where_to_apply in ["y", "both"]:
            if self.per_channel:
                gauss_y = np.random.normal(
                    self.mean, self.sigma, (y.shape[0], y.shape[1])
                )
            else:
                gauss_y = np.random.normal(self.mean, self.sigma, (y.shape[0]))
            y += gauss_y

        return X.astype(np.float32), y.astype(np.float32)


class MagnitudeWarping:
    """
    Magnitude warping changes the magnitude of each
    sample by convolving the data window with a smooth curve varying around one
    https://dl.acm.org/doi/pdf/10.1145/3136755.3136817

    :param sigma: Standard deviation for the random warping. Default is 0.2.
    :type sigma: float

    :param n_knots: Number of knots used for warping curve. Default is 4.
    :type n_knots: int
    """

    def __init__(
        self,
        sigma: float = 0.2,
        n_knots: int = 4,
        where_to_apply: str = "both",  # "x", "y", "both",
        p: float = 0.5,
    ) -> None:
        assert where_to_apply in ["x", "y", "both"], "where_to_apply is wrong!"
        self.sigma = sigma
        self.n_knots = n_knots
        self.where_to_apply = where_to_apply
        self.p = p

    def _warp(self, X):
        n_timesteps = X.shape[0]
        if X.ndim == 1:
            n_features = 1
        else:
            n_features = X.shape[1]

        orig_steps = np.arange(n_timesteps)
        random_warps = np.random.normal(
            loc=1.0, scale=self.sigma, size=(self.n_knots + 2, n_features)
        )
        warp_steps = (
            np.ones((n_features, 1))
            * (np.linspace(0, n_timesteps - 1.0, num=self.n_knots + 2))
        ).T

        warper_x = np.array(
            [
                scipy.interpolate.CubicSpline(warp_steps[:, dim], random_warps[:, dim])(
                    orig_steps
                )
                for dim in range(n_features)
            ]
        ).T.squeeze()
        return X * warper_x

    def generate(self, X: Tensor, y: Optional[Tensor] = None) -> Tuple[Tensor, Tensor]:
        # probabilistic early exit
        if np.random.rand() > self.p:
            return X, y

        if self.where_to_apply in ["x", "both"]:
            X = self._warp(X)
        if self.where_to_apply in ["y", "both"]:
            y = self._warp(y)

        return X.astype(np.float32), y.astype(np.float32)


class WindowWarping:
    """
    https://halshs.archives-ouvertes.fr/halshs-01357973/document
    :param window_ratio: The ratio of the window size relative to the total number of timesteps.
        Default is 0.2.
    :type window_ratio: float

    :param scale: A tuple specifying the scale range for warping.
        Default is (0.25, 1.0).
    :type scale: tuple
    """

    def __init__(
        self,
        window_ratio: float = 0.2,
        scales: Tuple = (0.25, 1.0),
        where_to_apply: str = "both",  # "x", "y", "both",
        p: float = 0.5,
    ) -> None:
        self.window_ratio = window_ratio
        self.scales = scales
        self.where_to_apply = where_to_apply
        self.p = p

    def _warp(self, X):
        n_timesteps = X.shape[0]
        if X.ndim == 1:
            is_X_1d = True
            X = X.reshape(-1, 1)
        else:
            is_X_1d = False
        n_features = X.shape[1]

        scales = np.random.choice(self.scales)
        warp_size = max(np.round(self.window_ratio * n_timesteps).astype(np.int64), 1)

        result = np.zeros((n_timesteps, n_features))

        window_start = np.random.randint(low=0, high=n_timesteps - warp_size)
        window_end = window_start + warp_size
        for dim in range(n_features):
            start_seg = X[:window_start, dim]
            warp_ts_size = max(round(warp_size * scales), 1)
            window_seg = np.interp(
                x=np.linspace(0, warp_size - 1, num=warp_ts_size),
                xp=np.arange(warp_size),
                fp=X[window_start:window_end, dim],
            )
            end_seg = X[window_end:, dim]
            warped = np.concatenate((start_seg, window_seg, end_seg))
            result[:, dim] = np.interp(
                np.arange(n_timesteps),
                np.linspace(0, n_timesteps - 1.0, num=warped.size),
                warped,
            ).T

        return result.squeeze()

    def generate(
        self,
        X: Tensor,
        y: Optional[Tensor] = None,
    ) -> Union[Tensor, Tuple[Tensor, Tensor]]:
        """
        Generates augmented samples via MagnitudeWarping for (X, y)

        :param X: Input data tensor of shape (n_data, n_timesteps, n_features).
        :type X: Tensor

        :param y: Optional labels tensor. If provided, labels will also be returned
        :type y: Optional[Tensor]
        """
        # probabilistic early exit
        if np.random.rand() > self.p:
            return X, y

        if self.where_to_apply in ["x", "both"]:
            X = self._warp(X)
        if self.where_to_apply in ["y", "both"]:
            y = self._warp(y)

        return X.astype(np.float32), y.astype(np.float32)


def prepare_X_meta(cfg: OmegaConf, X: pd.DataFrame) -> tuple:
    """load preprocessed observation data, remove nan instances and return cv object"""
    if cfg.is_timeseries_forecast and cfg.num_outputs > 1:
        assert False, "Write your elegant code here!"

    if cfg.model_name in cfg.model_using_3d_obs and not cfg.is_lag_used:
        assert 0, (
            "model and input processing description does not match !!! \n "
            "Example : time series 3D data 뽑아야 하는데 lagging 날리는 옵션 넣는 경우"
        )

    # 이중 column 처리
    if not (cfg.is_step4 and "reproduce" in cfg.exp_name):
        names = get_singleColName_from_multiCol(X.columns)
        X = X.set_axis(names, axis=1)

    # predict결과 합쳐서 reproduce할때 meta없어서 못돌리면 안되니 추가 처리함
    if cfg.is_step4 and len(X.filter(like="typhoon").columns) == 0:
        X_for_typhoon = joblib.load(cfg.processed_obs_Xy_path)["x"]

        names = get_singleColName_from_multiCol(X_for_typhoon.columns)
        X_for_typhoon = X_for_typhoon.set_axis(names, axis=1)
        X_for_typhoon = X_for_typhoon.filter(like="typhoon")

        itsct = X.index.intersection(X_for_typhoon.index)
        X_for_typhoon = X_for_typhoon.loc[itsct]
        assert sum(X_for_typhoon.index != X.index) == 0
        X = pd.concat([X, X_for_typhoon], axis=1)

    #     # multi-index를 쓰는 경우 어떻게 활용하는지 테스트 잠깐 ...
    #     # test1 = X.loc["2013-01-01 02:00:00" : "2013-01-01 04:00:00"]
    #     # test1 = X.xs("2013-01-01 02:00:00", level=1)
    #     # test2 = X.xs("외연도", level=0)

    #     for site_idx in range(len(site_boundary) - 1):
    #         X_tmp = X.iloc[
    #             :, site_boundary[0 + site_idx] : site_boundary[1 + site_idx]
    #         ]
    #         if X_tmp.site[0] == cfg.site:
    #             break

    # accessory informations for miscellaneous processing
    meta = {}  # datetime, is_typhoon
    for item in cfg.meta_types:
        if "typhoon" in item:
            for item_tmp in X.filter(like=item).columns:
                meta[item_tmp] = X[item_tmp]
        elif not cfg.is_step4:
            meta[item] = X[item]

    # remove meta from X
    if not cfg.is_step4:
        X = X.drop(columns=list(meta.keys()))

    # remove nan for X and y
    drop_mask = X.isna().any(axis=1) if X.ndim > 1 else X.isna()
    X_nonan = X.iloc[np.flatnonzero(~drop_mask)]

    # apply to meta informations
    for key in meta.keys():
        meta[key] = meta[key].loc[~drop_mask]

    if cfg.check_obs_missing_ratio:
        print(f"missing ratio of X : {sum(drop_mask) / len(X) * 100 :.2f}")
        for col in X.columns:
            feat_tmp = X[col]
            missing_one_feat = sum(feat_tmp.isna()) / len(feat_tmp) * 100
            print(f"missing ratio of {col} : {missing_one_feat :.2f}")
        print()

    assert not X_nonan.isna().sum().sum()

    cv = Custom_kfold_CV(cfg)

    return X_nonan, cv, meta


def preprocess_pipeline_HTY_columnWise_and_save(cfg: OmegaConf) -> None:
    """preprocessing whole procedures.
    y를 여기서 추출하지 않고, step2 과정에서 뽑는다. 여기서는 전체를 저장하고 반환.
    """
    df_obs = merge_observatories_and_qc(cfg)

    df_typhoon = get_typhoon_information(cfg, df_obs)

    assert (
        len(df_typhoon.index.difference(df_obs.index)) == 0
    ), "df_obs에는 없는 태풍정보 기간이 있으므로 추가처리 필요"

    # merge typhoon information
    for col in df_typhoon.columns:
        df_obs[col] = df_typhoon[col]
        mask = df_obs.index[df_obs[col].isna()]
        df_obs.loc[mask, col] = 0
        assert df_obs[col].isna().sum() == 0

    print(f"{len(df_typhoon)} hours of typhoon informations updated !")

    # save
    if not cfg.processed_obs_Xy_path.endswith(".pkl"):
        save_fullPath = (
            f"{cfg.processed_obs_Xy_path}/{cfg.station}_{cfg.data_obs_suffix}.pkl"
        )
    else:
        save_fullPath = cfg.processed_obs_Xy_path

    joblib.dump({"data": df_obs}, save_fullPath)


def merge_observatories_and_qc(cfg: OmegaConf) -> pd.DataFrame:
    """KMA, ASOS, KHOA, 홍수통제소 순서대로 자료 합치고, 간단한 QC진행.
    그냥 모든 폴더를 recursive하게 읽도록 하면 구현은 깔끔해지지만,
    자료 별 예외처리 등이 달라서 구현 일일히 함
    """
    # main csv
    csv = pd.DataFrame(
        index=pd.date_range(
            cfg.experiment_start_date,
            cfg.experiment_end_date,
            freq=cfg.time_interval,
            inclusive="left",
        )
    )
    # laod buoyKMA
    csv_buoyKMA_dirs = os.listdir(f"{cfg.data_path}/{cfg.station}/해양기상부이")
    for i, csv_buoyKMA in enumerate(csv_buoyKMA_dirs):
        csv_buoyKMA_tmp = pd.read_csv(
            f"{cfg.data_path}/{cfg.station}/해양기상부이/{csv_buoyKMA}",
            encoding="euc-kr",
        )

        # rename columns
        new_name_buoyKMA = [
            item + "-buoyKMA" if item != "datetime" else item
            for item in RENAMER_KMA.values()
        ]
        new_name_buoyKMA_dict = {
            item: value for item, value in zip(RENAMER_KMA.values(), new_name_buoyKMA)
        }
        csv_buoyKMA_tmp = csv_buoyKMA_tmp.rename(columns=RENAMER_KMA)[
            RENAMER_KMA.values()
        ]
        csv_buoyKMA_tmp = csv_buoyKMA_tmp.rename(columns=new_name_buoyKMA_dict)

        # set index as datetime and sort ascending order
        csv_buoyKMA_tmp.datetime = pd.to_datetime(csv_buoyKMA_tmp.datetime)
        csv_buoyKMA_tmp = csv_buoyKMA_tmp.set_index("datetime")
        csv_buoyKMA_tmp.sort_index(inplace=True)

        csv_buoyKMA_tmp.drop_duplicates(keep="last", inplace=True)

        # column 별로 이름 다르게 csv에 합치기
        # ex: KMAbuoy1, KMAbuoy2, ...
        for feat in new_name_buoyKMA[1:]:
            csv[f"{feat}{i + 1}"] = csv_buoyKMA_tmp[feat]

    # load ASOS
    csv_asos_dirs = os.listdir(f"{cfg.data_path}/{cfg.station}/종관기상관측")
    if len(csv_asos_dirs) == 0:
        csv[f"rain"] = 0.0
        csv[f"solarRadiation"] = 0.0
    else:
        for i, csv_asos in enumerate(csv_asos_dirs):
            csv_asos_tmp = pd.read_csv(
                f"{cfg.data_path}/{cfg.station}/종관기상관측/{csv_asos}",
                encoding="euc_kr",
            )
            # csv_hongsu.index = pd.to_datetime(csv_hongsu.index)
            csv_asos_tmp = csv_asos_tmp.replace(" ", np.nan)
            csv_asos_tmp.일시 = pd.to_datetime(csv_asos_tmp.일시)
            csv_asos_tmp = csv_asos_tmp.set_index("일시")
            csv_asos_tmp.sort_index(inplace=True)

            assert (
                "강수량(mm)" in csv_asos_tmp.columns
            ), "Another string format is shown!"
            csv[f"rain{i + 1}"] = csv_asos_tmp["강수량(mm)"]
            # matching index에만 추가됨
            csv[f"rain{i + 1}"] = csv[f"rain{i + 1}"].fillna(0.0)

            if "일사량" in csv_asos_tmp.columns:
                csv[f"solarRadiation{i + 1}"] = csv_asos_tmp["일사량"]
                # matching index에만 추가됨
            elif "일사(MJ/m2)" in csv_asos_tmp.columns:
                csv[f"solarRadiation{i + 1}"] = csv_asos_tmp["일사(MJ/m2)"]
                # matching index에만 추가됨
            else:
                raise ValueError("일사량 column이 없음")

            csv[f"solarRadiation{i + 1}"] = csv[f"solarRadiation{i + 1}"].fillna(0.0)

    # load buoyKHOA

    csv_buoyKHOA_dirs = os.listdir(f"{cfg.data_path}/{cfg.station}/해양관측부이")
    if len(csv_buoyKHOA_dirs) > 0:
        assert len(csv_buoyKHOA_dirs) == 1, "해양관측부이는 하나라는 가정함"
        csv_buoyKHOA = csv_buoyKHOA_dirs[0]

        csv_buoyKHOA = pd.read_csv(
            f"{cfg.data_path}/{cfg.station}/해양관측부이/{csv_buoyKHOA}",
            encoding="euc_kr",
            low_memory=False,
        )
        csv_buoyKHOA.관측시간 = pd.to_datetime(csv_buoyKHOA.관측시간)
        csv_buoyKHOA = csv_buoyKHOA.set_index("관측시간")
        csv_buoyKHOA.index = csv_buoyKHOA.index.rename("datetime")
        csv_buoyKHOA.sort_index(inplace=True)

        # 210901 00:00부터 염분이 사라지고 칼럼인덱스가 하나씩 줄어들어서 예외처리.
        index_debug = csv_buoyKHOA.index.get_loc("2021-09-01 00:00:00")
        csv_buoyKHOA_error = csv_buoyKHOA[index_debug:]
        csv_buoyKHOA_normal = csv_buoyKHOA.iloc[:index_debug]

        errorFix_column_index = [
            csv_buoyKHOA_normal.columns.get_loc(item) - 1
            for item in list(RENAMER_KHOA.keys())
        ]

        columns_after = csv_buoyKHOA_error.columns[errorFix_column_index]
        csv_buoyKHOA_error = csv_buoyKHOA_error.loc[:, columns_after]
        RENAMER_KHOA_error = {
            columns_after[i]: list(RENAMER_KHOA.values())[i]
            for i in range(len(RENAMER_KHOA))
        }
        csv_buoyKHOA_error = csv_buoyKHOA_error.rename(columns=RENAMER_KHOA_error)[
            RENAMER_KHOA_error.values()
        ]

        csv_buoyKHOA_normal = csv_buoyKHOA_normal.rename(columns=RENAMER_KHOA)[
            RENAMER_KHOA.values()
        ]

        csv_buoyKHOA_refined = pd.concat(
            [csv_buoyKHOA_normal, csv_buoyKHOA_error], axis=0
        )

        csv_buoyKHOA_refined.drop_duplicates(keep="last", inplace=True)

        # 여기서 30분 간격 -> 1시간 간격으로 변경됨
        csv_buoyKHOA_refined_resampleAvg = (
            csv_buoyKHOA_refined.replace("-", np.nan)
            .astype(float)
            .resample(cfg.time_interval)
            .mean()
        )

        intersection = csv.index.intersection(csv_buoyKHOA_refined_resampleAvg.index)

        for feature in ["ap", "wh", "ws", "wp"]:
            csv[f"{feature}-buoyKHOA"] = np.nan
            csv.loc[intersection, f"{feature}-buoyKHOA"] = (
                csv_buoyKHOA_refined_resampleAvg.loc[intersection, f"{feature}"]
            )

            # 통영 ws가 이상한 값이므로, -1 값으로 채우기
            if "ws" in feature:
                csv[f"{feature}-buoyKHOA"] = -1

    # load 홍수통제소
    csv_hongsu_dirs = os.listdir(f"{cfg.data_path}/{cfg.station}/홍수통제소")
    if len(csv_hongsu_dirs) > 0:
        for i, csv_hongsu in enumerate(csv_hongsu_dirs):
            csv_hongsu_tmp = pd.read_csv(
                f"{cfg.data_path}/{cfg.station}/홍수통제소/{csv_hongsu}",
                encoding="euc_kr",
                index_col="시간",
            )
            csv_hongsu_tmp.index = pd.to_datetime(csv_hongsu_tmp.index)
            csv_hongsu_tmp.sort_index(inplace=True)
            csv_hongsu_tmp = csv_hongsu_tmp.replace(" ", np.nan).astype(float)
            csv[f"riverHeight{i + 1}"] = csv_hongsu_tmp.수위
    else:
        csv[f"riverHeight"] = 1

    assert len(csv) > 0, "recorded csv has no informations !"

    # wh값 m를 cm로 변환
    csv[csv.filter(like="wh").columns] *= 100

    # riverHeight m를 cm로 변환
    for feat in csv.filter(like="riverHeight").columns:
        csv[feat] *= 100

    # =========== qc ===========
    # 기압 튀는값 제거
    csv = csv.replace("-", np.nan)
    csv = csv.astype(float)

    assert is_equivalent_time_interval(
        csv.index, pd.Timedelta(cfg.time_interval)
    ), "There is missing timepoint. diff method will lead to nonsensical value!"

    for feat in csv.filter(like="ap").columns:
        csv.loc[csv[feat].diff().abs() >= 20, feat] = np.nan

    # 풍속 0값 제거
    for feat in csv.filter(like="ws").columns:
        csv.loc[csv[feat] == 0, feat] = np.nan

    # wh 0값 제거
    for feat in csv.filter(like="wh").columns:
        csv.loc[csv[feat] == 0, feat] = np.nan

    # 전후 3시간 선형보간
    csv = csv.interpolate(method="linear", limit_direction="both", axis=0, limit=3)

    # 풍속 moving average처리
    if cfg.preprocess_ws_window_in_hour is not None:
        for feat in csv.columns:
            if "ws" in feat:
                csv[feat] = (
                    csv[feat]
                    .rolling(
                        f"{cfg.preprocess_ws_window_in_hour * 60}T",
                        min_periods=cfg.min_periods,
                    )
                    .mean()
                )

    # 조위관측소 값 추가하기
    csvs = os.listdir(f"{cfg.data_path}/{cfg.station}/조위관측소")

    assert len(csvs) > 0, "no Tide observatory csv available !"
    items = []
    for csv_name in csvs:
        csv_path = f"{cfg.data_path}/{cfg.station}/조위관측소/{csv_name}"
        df_tmp = pd.read_csv(csv_path, encoding="euc-kr")
        df_tmp = df_tmp.set_index("Time")  # record_time
        df_tmp.index = pd.to_datetime(df_tmp.index)
        df_tmp = df_tmp.sort_index()
        # 1시간 간격 resampling
        # df = df.iloc[::INTERVAL]
        # df = df.resample(f"{INTERVAL}T").mean()

        items.append(df_tmp)

    df_tidePred_TWH = pd.concat(items, axis=0)
    df_tidePred_TWH = df_tidePred_TWH.sort_index()
    df_tidePred_TWH.rename(columns={"prd_tide": "predTide"}, inplace=True)

    assert is_equivalent_time_interval(
        df_tidePred_TWH.index, pd.Timedelta(cfg.time_interval)
    ), "Invalid time interval!"

    df_tidePred_TWH.rename(columns={"조위(cm)": "TWH"}, inplace=True)

    # diff 절댓값이 200 이상인 값 nan처리: 그당시 시계열을보니깐
    # 어떤건 날려도되고 어떤건 날리면 안될거같은 시계열이 섞였음.
    # 결국은 수동QC를 13개지점 11년치를 수행해야할거같음.
    if cfg.do_codeBasedQC:
        _df = df_tidePred_TWH["TWH"]
        outlier_idx = _df.index[
            np.abs(_df.diff().values) > 2 * cfg.residual_outlier_threshold
        ]
        df_tidePred_TWH.loc[outlier_idx, "TWH"] = np.nan

    # FIXME incheon 2019-09-07 16:00:00 근처에 빈 기간 interpolation해서 태풍기간
    if cfg.station == "Incheon":
        _tmp = df_tidePred_TWH.loc["2019-09-07 11:00:00":"2019-09-07 21:00:00"]["TWH"]
        _tmp = _tmp.interpolate(method="linear", limit_direction="forward")
        df_tidePred_TWH.loc["2019-09-07 11:00:00":"2019-09-07 21:00:00", "TWH"] = (
            np.expand_dims(_tmp.values, -1)
        )

    # TWH -100 값 제거, 100m 이상값 nan처리
    df_tidePred_TWH.loc[df_tidePred_TWH["TWH"] == -100.0, "TWH"] = np.nan
    df_tidePred_TWH.loc[np.abs(df_tidePred_TWH["TWH"]) >= 10000.0, "TWH"] = np.nan

    # TWH, predTide만 뽑아서 반환
    df_tidePred_TWH_select = df_tidePred_TWH[["TWH", "predTide"]]
    csv = pd.concat([csv, df_tidePred_TWH_select], axis=1)
    return csv


class Custom_kfold_CV:
    """Define kfold evaluation split points using StratifiedGroupKFold"""

    def __init__(self, cfg: OmegaConf):
        self.cfg = cfg
        self.cv_periods = cfg.cv_periods
        self.split_method = KFold(n_splits=cfg.val_split_ratio)

    def split_kfold(
        self,
        indices: pd.core.indexes.datetimes.DatetimeIndex,
        X: pd.DataFrame = None,
        y_dummy: pd.DataFrame = None,
    ) -> Generator[list, list, list]:
        for period in self.cv_periods:
            test_mask = np.logical_and(period[0] < indices, indices <= period[1])

            indices_test = np.flatnonzero(test_mask)
            indices_trVal = np.flatnonzero(~test_mask)

            if isinstance(self.split_method, StratifiedGroupKFold):
                X_trainVal = X.iloc[indices_trVal]
                # class없는 regression task에서 그룹설정 하기위한 꼼수
                y_dummy = np.random.randint(0, 4, len(indices))
                groups = indices.year * 366 + indices.dayofyear

                idices_train, idices_valid = list(
                    self.split_method.split(X_trainVal, y_dummy, groups=groups)
                )[0]
            elif isinstance(self.split_method, KFold):
                idices_train, idices_valid = list(
                    self.split_method.split(indices_trVal)
                )[0]
            else:
                raise ValueError("Unkown split method !")

            newIdices_train = indices_trVal[idices_train]
            newIdices_valid = indices_trVal[idices_valid]

            assert len(set(newIdices_train) & set(newIdices_valid)) == 0
            assert len(set(newIdices_train) & set(indices_test)) == 0
            assert len(set(newIdices_valid) & set(indices_test)) == 0
            assert len(test_mask) == len(set(idices_valid)) + len(
                set(newIdices_train)
            ) + len(set(indices_test))

        yield newIdices_train, newIdices_valid, indices_test

    def split_using_Xy(
        self, X: Union[np.ndarray, dict], y: pd.DataFrame
    ) -> Generator[np.ndarray, np.ndarray, np.ndarray]:
        """Drop nan values and get index of each split
        X, y가 같은 길이 가진다는 가정 하에 y의 datetime index가지고 split
        Args:
            X (Union[np.ndarray, dict]): design matrix.
                when 2d, ndarray
                when 3d, dict["X_obs":ndarray, "X_img":list]
            y (pd.Dataframe): label with time information columns.
        """
        if isinstance(X, dict):
            X = X["X_obs"]

        assert len(X) == len(y), "X and y have different length !"

        for period in self.cv_periods:
            test_mask = np.logical_and(period[0] < y.index, y.index <= period[1])
            X_train = X[~test_mask]
            y_train = y[~test_mask]

            indices_test = np.flatnonzero(test_mask)
            trVal_idx = np.flatnonzero(~test_mask)

            if (
                self.cfg.is_step4
                and not self.cfg.is_step4_predictStep
                and not self.cfg.analyze_trainSet
            ):
                idices_train = np.array([0, 1])
                idices_valid = np.array([0, 1])
            else:
                # class없는 regression task에서 그룹설정 하기위한 꼼수
                y_dummy = np.random.randint(0, 4, len(y_train))
                groups = y_train.index.year * 366 + y_train.index.dayofyear

                idices_train, idices_valid = list(
                    self.SGKFold.split(X_train, y_dummy, groups=groups)
                )[0]

                idices_train = trVal_idx[idices_train]
                idices_valid = trVal_idx[idices_valid]

                assert len(set(idices_train) & set(idices_valid)) == 0
                assert len(set(idices_train) & set(indices_test)) == 0
                assert len(set(idices_valid) & set(indices_test)) == 0
                assert len(test_mask) == len(set(idices_valid)) + len(
                    set(idices_train)
                ) + len(set(indices_test))

            yield idices_train, idices_valid, indices_test


def calc_typhoon_dist_in_kilometer(
    site_latlon: tuple, typhoon_lat: pd.Series, typhoon_lon: pd.Series
) -> list:
    """calculate distance between typhoon and observation site
    : WGS84 좌표계 사용해서 거리 계산, km단위로 반환
    """
    # dist = np.sqrt((latlon[0] - lat) ** 2 + (latlon[1] - lon) ** 2)
    from pyproj import Geod

    geod = Geod(ellps="WGS84")

    lat_site = [site_latlon[0]] * len(typhoon_lat)
    lon_site = [site_latlon[1]] * len(typhoon_lon)

    _, _, distance = geod.inv(lon_site, lat_site, typhoon_lon, typhoon_lat)

    return distance / 1000


def calc_typhoon_dist(latlon: tuple, lat: pd.Series, lon: pd.Series) -> list:
    dist = np.sqrt((latlon[0] - lat) ** 2 + (latlon[1] - lon) ** 2)
    return dist


def get_typhoon_information(cfg: OmegaConf, x: pd.DataFrame) -> List[pd.Index]:
    """
    read typhoon information and return the DataFrame of all typhoons
    정시 중심 기압, 12시간 예측 중심기압, 24시간 예측 중심기압
    정시 최대 풍속, 12시간 예측 최대 풍속, 24시간 예측 최대 풍속
    """
    assert "typhoon" in cfg.meta_types, "typhoon information is necessary!"

    csvs = os.listdir(cfg.typhoon_csv_path)

    if cfg.typhoon_by == "RSMC":
        rsmc_info = joblib.load("data/typhoon_10year_forecast/typhoon_info.pkl")

    records = []
    csvs = [item for item in csvs if item.endswith("csv")]
    for csv_name in csvs:
        name = csv_name.split("_")[-1][:-4]

        if cfg.typhoon_by == "RSMC":
            idx = [i for i in range(len(rsmc_info)) if rsmc_info[i][1] == name][0]

            # year / name / info
            info = np.array(rsmc_info[idx][2])
            # Time of analysis / Indicator / Grade / Latitude / Longitude / ...
            # Central pressure(hPa) / Maximum sustained wind speed(knot)

            # 풍속 0 아닌것으로 추출: 하니까 파고 높은 시기도 날라가네 .. 없애지 말고 길~게 봐야겠다
            # info = np.array([item for item in info if item[-1] != 0])
            df_info = pd.DataFrame(
                columns=["datetime", "lat", "lon", "pressure", "ws"],
                data=info[:, [0, 3, 4, 5, 6]],
            )
            df_info.datetime = pd.to_datetime(df_info.datetime, format="%y%m%d%H")
            df_info.lat = df_info.lat / 10
            df_info.lon = df_info.lon / 10
            df_info.ws = df_info.ws * 0.514444  # knot to m/s

        elif cfg.typhoon_by == "KMA":
            csv = pd.read_csv(f"{cfg.typhoon_csv_path}/{csv_name}", encoding="euc-kr")
            csv_obs = csv[csv["분석예측"] == 0]

            csv_processed = pd.DataFrame(
                index=pd.to_datetime(csv_obs["분석시간"]),
                columns=cfg.typhoon_info_to_use,
            )
            time_indices_interpolated = pd.date_range(
                csv_processed.index.min(),
                csv_processed.index.max(),
                freq=cfg.time_interval,
            )

            # prepare one typhoon interpolation version
            df_one_typhoon_interpolated = pd.DataFrame(index=time_indices_interpolated)

            # calc typhoon distance
            typhoon_dist = calc_typhoon_dist(
                LAT_LON_DICT_tideObservatory[cfg.station],
                csv_obs["위도"],
                csv_obs["경도"],
            )
            typhoon_dist.name = "typhoon_dist"
            typhoon_dist.index = csv_processed.index

            # typhoon record search and record start !
            for toi in csv_obs["분석시간"]:
                toi_tmp = csv["분석시간"] == toi

                idx = csv[toi_tmp].index[0]

                delta_12h = np.flatnonzero(csv[toi_tmp]["예측간격"] == 12)
                delta_24h = np.flatnonzero(csv[toi_tmp]["예측간격"] == 24)

                assert len(delta_12h) < 2 and len(delta_24h) < 2

                idx_12h_or_None = None if len(delta_12h) == 0 else idx + delta_12h[0]
                idx_24h_or_None = None if len(delta_24h) == 0 else idx + delta_24h[0]

                tmp_time_index = pd.to_datetime(csv.loc[idx, "분석시간"])

                # record 0h data
                csv_processed.loc[tmp_time_index, "typhoonAP-00"] = csv.loc[
                    idx, "중심기압"
                ]
                csv_processed.loc[tmp_time_index, "typhoonWS-00"] = csv.loc[
                    idx, "최대풍속"
                ]

                # record 12h data
                if (
                    idx_12h_or_None is not None
                    and csv.loc[idx_12h_or_None, "분석예측"] == 1
                    and csv.loc[idx_12h_or_None, "예측간격"] == 12
                ):
                    csv_processed.loc[tmp_time_index, "typhoonAP-12"] = csv.loc[
                        idx_12h_or_None, "중심기압"
                    ]
                    csv_processed.loc[tmp_time_index, "typhoonWS-12"] = csv.loc[
                        idx_12h_or_None, "최대풍속"
                    ]
                else:
                    csv_processed.loc[tmp_time_index, "typhoonAP-12"] = 0  # 결측값
                    csv_processed.loc[tmp_time_index, "typhoonWS-12"] = 0  # 결측값

                # record 24h data
                if (
                    idx_24h_or_None is not None
                    and csv.loc[idx_24h_or_None, "분석예측"] == 1
                    and csv.loc[idx_24h_or_None, "예측간격"] == 24
                ):
                    csv_processed.loc[tmp_time_index, "typhoonAP-24"] = csv.loc[
                        idx_24h_or_None, "중심기압"
                    ]
                    csv_processed.loc[tmp_time_index, "typhoonWS-24"] = csv.loc[
                        idx_24h_or_None, "최대풍속"
                    ]
                else:
                    csv_processed.loc[tmp_time_index, "typhoonAP-24"] = 0  # 결측값
                    csv_processed.loc[tmp_time_index, "typhoonWS-24"] = 0  # 결측값

            # WS와 AP는 크고 작음에 따른 물리적 의미가 반대이므로 다르게 처리
            APs = csv_processed.filter(like="AP").columns
            WSs = csv_processed.filter(like="WS").columns

            for idx in csv_processed.index:
                # 1050 기준으로 얼마나 떨어지는지 보기
                ap_delta = 1050 - csv_processed.loc[idx, APs]
                ap_delta[ap_delta == 1050] = 0
                assert sum(ap_delta < 0) == 0, "ap over 1050 is exist !!!!"

                multiplier = 1 + np.exp(-typhoon_dist[idx] / 20)
                csv_processed.loc[idx, APs] = ap_delta * multiplier
                csv_processed.loc[idx, WSs] = csv_processed.loc[idx, WSs] * multiplier

            # linear interpolation for one typhoon
            df_one_typhoon_interpolated[csv_processed.columns] = csv_processed
            df_one_typhoon_interpolated = df_one_typhoon_interpolated.astype(float)
            df_one_typhoon_interpolated.interpolate(
                "linear", axis=0, limit=6, inplace=True
            )
            assert sum(df_one_typhoon_interpolated.isna().any(axis=1)) == 0
            assert is_equivalent_time_interval(
                df_one_typhoon_interpolated.index, pd.Timedelta(cfg.time_interval)
            )

            # 일단 이렇게 산정함 이것도 엄밀한 기준은 아니긴 함
            assert cfg.typhoon_period_by == "waveheight"

            intersect = x.index.intersection(df_one_typhoon_interpolated.index)
            assert len(intersect) > 0

            # 태풍시기 가장 높은 파고 기준
            x_tmp = x.loc[intersect].filter(like="wh")

            toi_highWH_all = []
            for x_tmp_col in x_tmp:
                criteria_time = x_tmp.index[x_tmp[x_tmp_col].argmax()]

                toi_highWH = pd.date_range(
                    criteria_time - pd.Timedelta("12H"),
                    criteria_time + pd.Timedelta("12H"),
                    freq=cfg.time_interval,
                )
                toi_highWH_all.extend(toi_highWH)

            toi_highWH_all = sorted(list(set(toi_highWH_all)))

            itsct = df_one_typhoon_interpolated.index.intersection(toi_highWH_all)
            df_one_typhoon_interpolated = df_one_typhoon_interpolated.loc[itsct]
            records.append(df_one_typhoon_interpolated)

        else:
            raise ValueError("specify correct typhoon_by information source !")

    output = pd.concat(records, axis=0).sort_index()
    # index 중복인거 제거하려면 boolean으로 접근해야한다.
    # unique index뽑아 봤자 index사용하려고하면 중복된것들 모두 선택해버리므로.
    bool_unique = ~output.index.duplicated(keep="first")
    output = output[bool_unique]
    return output


def get_Xlag_Xfuture(cfg: OmegaConf, df: pd.DataFrame) -> tuple:
    """index, column변경하기, lagging 변수 추가 등"""

    # assert is_equivalent_time_interval(
    #     df.index, pd.Timedelta(cfg.time_interval)
    # ), "There is missing timepoint. shift method will lead to nonsensical value!"

    idx_original = df.index.copy()

    col_select = get_index_of_matching_substring(cfg.input_features, df.columns)

    # lagging 들어가는게 있고, lagging 안하는게 있고, 아예 빼는게 있고
    df_lag = df.drop(columns=df.columns.drop(df.columns[col_select]))
    df_nolag = df.drop(columns=df.columns[col_select])

    x_lag = pd.concat(
        [
            df_lag.shift(periods=lag, freq=cfg.time_interval).add_suffix(
                f"_lag{lag:02d}"
            )
            for lag in range(cfg.seq_len - 1, -1, -1)
        ],  # 양수 shift는 현재 자료를 미래로 보냄 (미래 입장에서 과거 자료를 가지게 되므로 lagging임)
        axis=1,  # column이 늘어남
    ).loc[idx_original]

    # 미래 자료는 양수에, 낮은 index부터 높은 index가 시간순서에 맞음
    x_future = pd.concat(
        [
            df_lag.shift(periods=-int(pred), freq=cfg.time_interval).add_suffix(
                f"_future{int(pred):02d}"
            )
            for pred in cfg.infer_hour_decoded
        ],
        axis=1,  # column이 늘어남
    )

    if "0" not in cfg.infer_hour_decoded:
        x_future.loc[idx_original[-1]] = np.nan
    # 현재 정보가 없으면, 마지막 인덱스 자료는 따로 처리해야함.
    # 마지막 인덱스 외에도, lagging시간보다 더 길게 결측이 연속되면 새로만들어진 y_dummy
    # 에 자료가 없게된다. 이럴경우는 미리 이런 인덱스 찾아서 예외처리 해도되고,
    # 그냥 나중에 결과적으로 나오는 인덱스를 예외처리해도 됨.
    # 일단 후자로 처리함.
    not_exis_idx = df.index.difference(x_future.index)
    x_future_final = x_future.loc[idx_original.difference(not_exis_idx)]
    for idx in not_exis_idx:
        x_future_final.loc[idx] = np.nan
    x_future_final.sort_index(inplace=True)

    assert (
        x_future_final.index != df.index
    ).sum() == 0, "index processing has some bug !!!"

    x_lag.index.name = "datetime"
    x_future_final.index.name = "datetime"

    x_lag.columns = get_multiColName_from_sinlgeCol(x_lag.columns)
    # x.to_csv(
    #     f"data/processed/{cfg.station}_obs_all_observatory_merged_lag.csv",
    #     encoding="euc-kr",
    # )

    assert (
        x_future_final.index != x_lag.index
    ).sum() == 0, "index processing has some bug !!!"

    # no_lag 데이터는 따로 dl model path를 따지 않고, 모든 lagging 시간에 동일하게 넣음
    x_nolag = pd.concat(
        [
            df_nolag.add_suffix(f"_lag{lag:02d}")
            for lag in range(cfg.seq_len - 1, -1, -1)
        ],  # 양수 shift는 현재 자료를 미래로 보냄 (미래 입장에서 과거 자료를 가지게 되므로 lagging임)
        axis=1,  # column이 늘어남
    )

    x_nolag.columns = get_multiColName_from_sinlgeCol(x_nolag.columns)

    # ML이랑 입력자료 종류 차이를 만들고싶지 않으면 TWH, 예측조위 lagging은 없애야함 !
    x_nolag.drop(columns=list(x_nolag.filter(regex="TWH").columns), inplace=True)
    x_nolag.drop(columns=list(x_nolag.filter(regex="predTide").columns), inplace=True)

    # merge x_lag, x_nolag
    x_lag = pd.concat([x_lag, x_nolag], axis=1)

    # 추후 inverse_scale등 작업 쉽게하려고 column 순서 바로잡기
    x_lag_columnReordered = x_lag[df.columns]

    return x_lag_columnReordered, x_future_final


def get_TWHfuture(cfg: OmegaConf, df_TWH_tidePred: pd.DataFrame) -> tuple:
    """TWH: Total Water Height
    TWH를 future로 뽑는 코드임. future를 뽑는 코드를 만들어서 get_Xlag_Xfuture
    랑 공유하면 좋을거같음.

    TideRes: TWH - predTide
    """
    infer_hours = [0] + [int(item) for item in cfg.infer_hour_decoded]

    # shift연산 전에 규칙적인 시간간격인지 반드시 check!
    assert is_equivalent_time_interval(
        df_TWH_tidePred.index, pd.Timedelta(cfg.time_interval)
    ), "There is missing timepoint. shift method will lead to nonsensical value!"

    # assert is_equivalent_time_interval(
    #     residual.index, pd.Timedelta(cfg.time_interval)
    # ), "There is missing timepoint. shift method will lead to nonsensical value!"

    idx_original = df_TWH_tidePred.index.copy()
    y_TWH = pd.concat(
        [
            df_TWH_tidePred.TWH.to_frame()
            .shift(periods=-pred, freq=cfg.time_interval)
            .add_suffix(f"_future{pred:02d}")
            for pred in infer_hours
        ],
        axis=1,  # column이 늘어남
    ).loc[idx_original]

    # y_res = pd.concat(
    #     [
    #         residual.shift(periods=-pred, freq=cfg.time_interval).add_suffix(
    #             f"_future{pred:02d}"
    #         )  # 미래의 정보를 현재로
    #         for pred in infer_hours
    #     ],
    #     axis=1,  # column이 늘어남
    # ).loc[idx_original]

    if not is_df_column_sorted_in_timeOrder(cfg, y_TWH, is_future=True):
        y_TWH = y_TWH.iloc[:, ::-1]
    # if not is_df_column_sorted_in_timeOrder(cfg, y_res, is_future=True):
    #     y_res = y_res.iloc[:, ::-1]

    return y_TWH


# def get_tideRes_lag(
#     df: pd.DataFrame, seq_len: int, freq: str = cfg.time_interval, is_lag0_included: bool = False
# ) -> pd.DataFrame:
#     # 미래 1시간 부터 미래 k시간 까지 residual 정보 추가하기. 0은 정답이니까 넣으면 안됨
#     if is_lag0_included:
#         final_idx = -1
#     else:
#         final_idx = 0

#     dummy = pd.concat(
#         [
#             df.shift(lag, freq=freq).add_suffix(f"_lag{lag:02d}")
#             for lag in range(seq_len, final_idx, -1)
#         ],
#         axis=1,  # column이 늘어남
#         # join="inner",
#     )
#     res_lag = pd.DataFrame(index=df.index, columns=dummy.columns)
#     res_lag[dummy.columns] = dummy

#     return res_lag


def replace_Xy_with_numerical_model(
    cfg: OmegaConf,
    X_nm: pd.DataFrame,
    y_nm: pd.DataFrame,
) -> tuple:
    for site in cfg.sites:
        site_idx = cfg.sites.index(site) + 1

        for feat in ["ap", "ws", "wh"]:
            nm_model = "CWW3" if feat == "wh" else "WRF"

            nm_tmp = pd.read_csv(
                f"data/수치모델/processed/{nm_model}_{cfg.station}_{site}_{feat}.csv",
                index_col="Unnamed: 0",
            )
            nm_tmp.index = pd.to_datetime(nm_tmp.index)

            if feat == "wh":
                new_idx = pd.date_range(
                    nm_tmp.index[0], nm_tmp.index[-1], freq=cfg.time_interval
                )
                nm_tmp_interp = pd.DataFrame(index=new_idx, columns=nm_tmp.columns)
                nm_tmp_interp.loc[nm_tmp.index] = nm_tmp.values
                nm_tmp_interp = nm_tmp_interp.astype(float)
                nm_tmp_interp.interpolate("linear", axis=0, inplace=True, limit=3)
                nm_tmp = nm_tmp_interp.copy()

            # numerical model, X의 intersection
            intersection_tmp = nm_tmp.index.intersection(X_nm.index)
            intersection = X_nm.index.intersection(intersection_tmp)

            nm_tmp = nm_tmp.loc[intersection]
            X_nm = X_nm.loc[intersection]
            y_nm = y_nm.loc[intersection]

            # extract laging and future informations
            nm_data_lag, nm_data_future = get_Xlag_Xfuture(cfg, nm_tmp)

            # 덮어쓸 칼럼 이름 미리 뽑기
            cols_X = X_nm.filter(like=f"{feat}-{cfg.y_keyword}{site_idx}").columns
            if feat == cfg.infer_feature:
                cols_y = y_nm.filter(like=f"{feat}-{cfg.y_keyword}{site_idx}").columns

                # residual 계산
                X_nm[cols_X] -= nm_data_lag.values

                if len(cols_y) != 0:
                    y_nm[cols_y] -= nm_data_future.values

            else:
                # residual 없이 값 자체를 lag에만 덮어쓰기
                X_nm[cols_X] = nm_data_lag.values

    return X_nm, y_nm, nm_data_lag, nm_data_future
