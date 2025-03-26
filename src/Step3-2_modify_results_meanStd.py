import os
import pandas as pd
import pathlib
import numpy as np
import joblib
import torch
import sklearn

from copy import copy, deepcopy
from torch.utils.data import DataLoader
from omegaconf import OmegaConf
from recorded_station_codes import khoa_tideObs_en2kr, khoa_tideObs_kr2code
from model.load_model import get_estimator, load_model
from utils_dl import get_evaluation_results_with_y
from recorded_dates import get_target_times_dict
from sklearn.metrics import f1_score


def is_satisty_criteria(df: pd.DataFrame, df_meta: pd.DataFrame) -> bool:
    # for every feature of criteria
    for i in range(len(df)):
        threshold_type = df_meta["threshold_type"].values[i]
        threshold1 = df_meta["threshold1"].values[i]
        threshold2 = df_meta["threshold2"].values[i]

        arr = df.iloc[i].values

        if threshold_type == 1:
            if not (arr > threshold1).any():
                return False
        elif threshold_type == 2:
            if not (arr < threshold1).any():
                return False
        elif threshold_type == 3:
            if not ((arr > threshold2) & (arr < threshold1)).any():
                return False
        elif threshold_type == 4:
            if not ((arr > threshold1) | (arr < threshold2)).any():
                return False
        else:
            raise ValueError("Invalid threshold type")

    return True


def select_and_inverseTransform_onlyResidual(cfg, infer, gt, dataset):
    """!!!! 지금은 마지막 인덱스만 선택하고 처리하도록 함
    나중에는 원하는 인덱스 / 여러인덱스가 적용되도록 함수바꿔야할지도? 아니면
    엄밀히는 kfold_cv함수에서 scalerIdx, selectIdx를 따로 정하듯이 코드 짜야할듯"""

    residual_idx = [
        idx
        for idx, name in enumerate(dataset.scaler.feature_names_in_)
        if name == "residual"
    ][0]

    # many-to-one이지만 마지막 차원이 살아있음
    infer = infer.squeeze()

    # inverse transform
    # gt_dummy = torch.zeros((len(gt), cfg.pred_len, cfg.fixed_params.enc_in))
    gt_dummy = torch.zeros(
        (len(gt), len(cfg.infer_hour_decoded), dataset.df.shape[1])
    )  # B x T x C
    gt_dummy[..., residual_idx] = infer
    infer_rescaled = dataset.inverse_transform(gt_dummy)[..., residual_idx]

    # selec feature of interest
    y_te_dummy = torch.zeros(
        (len(gt), len(cfg.infer_hour_decoded), dataset.df.shape[1])
    )  # B x T x C
    y_te_dummy[..., residual_idx] = gt
    gt_rescaled = dataset.inverse_transform(y_te_dummy)[..., residual_idx]

    return infer_rescaled, gt_rescaled


# input X 원본 복원
def revert_inputX(dataset, indices):
    assert isinstance(
        dataset.scaler, sklearn.preprocessing._data.StandardScaler
    ), "Only StandardScaler is supported"

    input_x = dataset.x[indices]
    for i in range(input_x.shape[-1]):
        idx = [
            idx
            for idx, name in enumerate(dataset.scaler.feature_names_in_)
            if name == dataset.cols_3d[i]
        ][0]

        # FIXME standard scaler라는 가정
        input_x[..., i] = (
            input_x[..., i] * np.sqrt(dataset.scaler.var_[idx])
            + dataset.scaler.mean_[idx]
        )
    return input_x


if __name__ == "__main__":
    """
    dataloader를 통해서 tr, val 데이터로 침수시점의 결과를 추출한다
    infer와 gt의 오차분포를 분석해서 보정을 얼마나 할지, 신뢰도는 얼마나 되는지 파악한다
    보정을 수행하고
    보정한 결과로 4단계 class 나눠서 성능을 계산한다
    보정 전 결과도 나눠서 성능을 비교한다
    저장
    """

    csv_path = "save/output/"
    csv_save_path = "save/miscellaneous/correction"

    root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path
    cfg = OmegaConf.load(f"{root_dir}/HTY_deploy/conf/config.yaml")

    dict_site2KMAarea = {
        "Incheon": "인천경기남부앞바다",
        "Janghang": "충남남부앞바다",
        "Tongyeong": "경남서부남해앞바다",
        "Yeonggwang": "전남북부서해앞바다",
        "Mokpo": "전남중부서해앞바다",
        "Jindo": "전남남부서해앞바다",
        "Wando": "전남서부남해앞바다",
        "Yeosu": "전남동부남해앞바다",
        "Sokcho": "강원북부앞바다",
        "Busan": "부산앞바다",
        "Jeju": "제주도북부앞바다",
        "Seongsanpo": "제주도동부앞바다",
        "Seogwipo": "제주도남부앞바다",
    }

    dict_site2KMAareaNum = {
        "Incheon": 2,
        "Janghang": 4,
        "Tongyeong": 12,
        "Yeonggwang": 7,
        "Mokpo": 8,
        "Jindo": 9,
        "Wando": 10,
        "Yeosu": 11,
        "Sokcho": 21,
        "Busan": 15,
        "Jeju": 23,
        "Seongsanpo": 26,
        "Seogwipo": 25,
    }

    # https://www.khoa.go.kr/hightide/manual/High_Tide_Manual.pdf
    dict_site2TideLevelThresh = {
        "Incheon": [886, 906, 953, 1000],
        "Janghang": [725, 745, 791, 838],
        "Tongyeong": [280, 300, 322, 345],
        "Yeonggwang": [670, 690, 731, 773],
        "Mokpo": [486, 506, 528, 550],
        "Jindo": [380, 400, 425, 450],
        "Wando": [401, 421, 445, 470],
        "Yeosu": [362, 382, 411, 440],
        "Sokcho": [59, 79, 107, 135],
        "Busan": [150, 170, 207, 245],
        "Jeju": [278, 298, 329, 360],
        "Seongsanpo": [223, 243, 281, 320],
        "Seogwipo": [303, 323, 354, 385],
    }

    cfg.pred_horizon = (
        cfg.pred_horizon["ML"] if not cfg.run_DL else cfg.pred_horizon["DL"]
    )

    # stations = cfg.station_list.non_fieldWork
    stations = [
        "Incheon",
        "Janghang",
        "Tongyeong",
        "Yeonggwang",
        "Mokpo",
        "Jindo",
        "Wando",
        "Yeosu",
        "Sokcho",
        "Busan",
        "Jeju",
        "Seongsanpo",
        "Seogwipo",
    ]

    report = pd.read_csv("save/miscellaneous/침수사례조사(보고서만).csv")

    df_score_record = pd.DataFrame(
        columns=[
            "num_samples",
            "mean",
            "std",
            "f1_ai_before_24",
            "f1_ai_after_24",
            "f1_ai_before_48",
            "f1_ai_after_48",
            "f1_astro_before_24",
            "f1_astro_after_24",
            "f1_astro_before_48",
            "f1_astro_after_48",
        ],
        index=stations,
    )
    for station in stations:
        print(f"\n\nProcessing {station}...")
        code = khoa_tideObs_kr2code[khoa_tideObs_en2kr[station]]
        code = code.replace("_", "-")

        kmaAreaNum = dict_site2KMAareaNum[station]
        kmaArea = dict_site2KMAarea[station]

        target_dict = get_target_times_dict(None, station_or_None=station)

        # find matching row from report
        bool1 = kmaArea == report["name(구역 변경 중)"]
        boo2 = [khoa_tideObs_en2kr[station] in item for item in report["지역"]]
        idx = [i for i, (a, b) in enumerate(zip(bool1, boo2)) if a and b]

        if len(idx) == 0:
            print(f"No rows found for {station}")
            continue

        samples = report.iloc[idx]
        times = samples["발생시각 시작/종료(유지시간)"]
        times = times.str.extract(
            r"(\d{4}\.\d{1,2}\.\d{1,2}\.? \d{1,2}:\d{2})/(\d{4}\.\d{1,2}\.\d{1,2}\.? \d{1,2}:\d{2})"
        )
        times.columns = ["start_time", "end_time"]
        times["start_time"] = pd.to_datetime(times["start_time"].str.replace(".", " "))

        # ai 예측은 그 전날 자정으로 세팅하자
        times_for_ai = [
            pd.to_datetime(f"{item.year} {item.month} {item.day}")
            for item in times["start_time"]
        ]

        # load ai model and dataset
        cfg_model = OmegaConf.load(f"models/DL/{station}/used_params.yaml")

        hparams = {}
        hparams.update(cfg_model.default_params)
        hparams.update(cfg_model.fixed_params)
        hparams.update(
            {"device": torch.device("cuda" if torch.cuda.is_available() else "cpu")}
        )
        hparams["enc_in"] = cfg_model.enc_in
        hparams["dec_in"] = cfg_model.dec_in

        # load model
        model = get_estimator(cfg_model, hparams)
        model, lr, epoch = load_model(
            model, f"models/DL/{station}/best_model_allSite.pt"
        )
        model = model.to(hparams["device"])

        # load dataset and dataloader
        _data = joblib.load(f"models/DL/{station}/data_providers_cv1.h5")

        preds_ai = []
        preds_astro = []
        gts = []
        biases_ai = []
        biases_astro = []
        for time in times_for_ai:
            # 밑에서 property를 계속 수정하고 있으니깐 deepcopy로 복사해서 사용하자
            dataset_tr = deepcopy(_data["dataset_tr"])
            dataset_tr.flag = "test"
            dataset_val = deepcopy(_data["dataset_val"])
            dataset_val.flag = "test"
            dataset_te = deepcopy(_data["dataset_te"])

            # time이 tr / val / te에 따라 다르게 나오는 문제 해결
            # time 보다 이전 시간을 기준으로 예측을 산출하고 비교해야지 됨.
            # 24시간을 기준으로 보정할까?
            time_1Dbefore = time - pd.Timedelta("1 day")
            time_1Dafter = time + pd.Timedelta("1 day")

            if time_1Dbefore in dataset_tr.time_indices_final:
                idx = dataset_tr.time_indices_final == time_1Dbefore
                assert idx.sum() > 0, f"Time {time_1Dbefore} not found in dataset_tr"

                dataset_tr_tmp = dataset_tr
                dataset_tr_tmp.time_indices_final = dataset_tr_tmp.time_indices_final[
                    idx
                ]

                dataset_tr_tmp.x = dataset_tr_tmp.x[idx]
                dataset_tr_tmp.y = dataset_tr_tmp.y[idx]
                dataloader = DataLoader(
                    dataset_tr_tmp,
                    sampler=None,
                    batch_size=1,
                    shuffle=False,
                    drop_last=False,
                    persistent_workers=True,
                    pin_memory=True,
                    num_workers=1,
                )

            elif time_1Dbefore in dataset_val.time_indices_final:
                idx = dataset_val.time_indices_final == time_1Dbefore
                assert idx.sum() > 0, f"Time {time_1Dbefore} not found in dataset_tr"

                dataset_val_tmp = dataset_val
                dataset_val_tmp.time_indices_final = dataset_val_tmp.time_indices_final[
                    idx
                ]
                dataset_val_tmp.x = dataset_val_tmp.x[idx]
                dataset_val_tmp.y = dataset_val_tmp.y[idx]
                dataloader = DataLoader(
                    dataset_val_tmp,
                    sampler=None,
                    batch_size=1,
                    shuffle=False,
                    drop_last=False,
                    persistent_workers=True,
                    pin_memory=True,
                    num_workers=1,
                )

            elif time_1Dbefore in dataset_te.time_indices_final:
                idx = dataset_te.time_indices_final == time_1Dbefore
                assert idx.sum() > 0, f"Time {time_1Dbefore} not found in dataset_tr"

                dataset_te_tmp = dataset_te
                dataset_te_tmp.time_indices_final = dataset_te_tmp.time_indices_final[
                    idx
                ]
                dataset_te_tmp.x = dataset_te_tmp.x[idx]
                dataset_te_tmp.y = dataset_te_tmp.y[idx]
                dataloader = DataLoader(
                    dataset_te_tmp,
                    sampler=None,
                    batch_size=1,
                    shuffle=False,
                    drop_last=False,
                    persistent_workers=True,
                    pin_memory=True,
                    num_workers=1,
                )
            else:
                print(f"Time {time_1Dbefore} not found in dataset_tr, val, te")
                continue

            # ?? 아래 조건에 아무 기간도 안걸리네 ...
            # 실제 침수랑
            # if time in target_dict["TYPHOON"]:
            #     category = "TYPHOON"
            # elif time in target_dict["METEO"]:
            #     category = "METEO"
            # elif time in target_dict["TOHT"]:
            #     category = "TOHT"

            batch_infer, batch_gt, accessories, indices = get_evaluation_results_with_y(
                cfg_model, model, dataloader, flag="test"
            )

            # y hat 후처리
            batch_infer, gt_tr = select_and_inverseTransform_onlyResidual(
                cfg_model, batch_infer, batch_gt, dataset_tr
            )

            tidePred = dataloader.dataset.df_TWH_predTide.loc[
                time_1Dbefore:time_1Dafter, "predTide"
            ]
            twh = dataloader.dataset.df_TWH_predTide.loc[
                time_1Dbefore:time_1Dafter, "TWH"
            ]
            astro = tidePred[1:]

            batch_infer = batch_infer + astro.values
            gt_te = gt_tr + astro.values
            astro = astro.values

            # !!! TODO: FIXME: 48시간 예측을 했는데
            # target시간의 수위랑 비교할건데
            # infer의 어느시점 자료랑 비교해야하나?
            # 가장 파고 높은 값을 기준으로 하자. infer와 gt의 argmax가 달라도..!!!
            pred_ai = batch_infer[0]
            gt = gt_te[0]
            bias_ai = gt.max() - pred_ai.max()
            bias_astro = gt.max() - astro.max()

            preds_astro.append(astro)
            preds_ai.append(pred_ai)
            gts.append(gt)
            biases_ai.append(bias_ai)
            biases_astro.append(bias_astro)

        print(f"biases ai {station}: {biases_ai}")
        print(f"biases astro: {station}", biases_astro)

        # with the distribution of biases, set correction rule
        mean_ai, std_ai = np.mean(biases_ai), np.std(biases_ai)
        mean_astro, std_astro = np.mean(biases_astro), np.std(biases_astro)
        print(f"mean_ai: {mean_ai}, std_ai: {std_ai}")
        print(f"mean_astro: {np.mean(biases_astro)}, std_astro: {np.std(biases_astro)}")

        # Correct predictions with mean and standard deviation
        corrected_preds_ai = [pred + mean_ai for pred in preds_ai]
        corrected_preds_astro = [pred + mean_astro for pred in preds_astro]

        # Calculate scores before and after correction
        classes_before_24_ai = []
        classes_before_48_ai = []
        classes_before_24_astro = []
        classes_before_48_astro = []
        classes_gt_24 = []
        classes_gt_48 = []
        for idx_pred, pred_ai in enumerate(preds_ai):
            class_before_24_ai = 0
            class_before_48_ai = 0
            class_before_24_astro = 0
            class_before_48_astro = 0
            class_gt_24 = 0
            class_gt_48 = 0
            for idx, thresh in enumerate(dict_site2TideLevelThresh[station]):
                if (pred_ai[:24] > thresh).any():
                    class_before_24_ai = idx + 1
                if (pred_ai[24:] > thresh).any():
                    class_before_48_ai = idx + 1
                if (gts[idx_pred][:24] > thresh).any():
                    class_gt_24 = idx + 1
                if (gts[idx_pred][24:] > thresh).any():
                    class_gt_48 = idx + 1
                if (preds_astro[idx_pred][:24] > thresh).any():
                    class_before_24_astro = idx + 1
                if (preds_astro[idx_pred][24:] > thresh).any():
                    class_before_48_astro = idx + 1

            classes_before_24_ai.append(class_before_24_ai)
            classes_before_48_ai.append(class_before_48_ai)
            classes_gt_24.append(class_gt_24)
            classes_gt_48.append(class_gt_48)
            classes_before_24_astro.append(class_before_24_astro)
            classes_before_48_astro.append(class_before_48_astro)

        classes_after_24_ai = []
        classes_after_48_ai = []
        for pred_fixed in corrected_preds_ai:
            class_after_24 = 0
            class_after_48 = 0
            for idx, thresh in enumerate(dict_site2TideLevelThresh[station]):
                if (pred_fixed[:24] > thresh).any():
                    class_after_24 = idx + 1
                if (pred_fixed[24:] > thresh).any():
                    class_after_48 = idx + 1
            classes_after_24_ai.append(class_after_24)
            classes_after_48_ai.append(class_after_48)

        classes_after_24_astro = []
        classes_after_48_astro = []
        for pred_fixed_astro in corrected_preds_astro:
            class_after_24 = 0
            class_after_48 = 0
            for idx, thresh in enumerate(dict_site2TideLevelThresh[station]):
                if (pred_fixed_astro[:24] > thresh).any():
                    class_after_24 = idx + 1
                if (pred_fixed_astro[24:] > thresh).any():
                    class_after_48 = idx + 1
            classes_after_24_astro.append(class_after_24)
            classes_after_48_astro.append(class_after_48)

        # ai before correction
        f1_ai_before_24 = f1_score(classes_before_24_ai, classes_gt_24, average="macro")
        f1_ai_before_48 = f1_score(classes_before_48_ai, classes_gt_48, average="macro")

        # ai after correction
        f1_ai_after_24 = f1_score(classes_after_24_ai, classes_gt_24, average="macro")
        f1_ai_after_48 = f1_score(classes_after_48_ai, classes_gt_48, average="macro")

        # astro before correction
        f1_astro_before_24 = f1_score(
            classes_before_24_astro, classes_gt_24, average="macro"
        )
        f1_astro_before_48 = f1_score(
            classes_before_48_astro, classes_gt_48, average="macro"
        )

        # astro after correction
        f1_astro_after_24 = f1_score(
            classes_after_24_astro, classes_gt_24, average="macro"
        )
        f1_astro_after_48 = f1_score(
            classes_after_48_astro, classes_gt_48, average="macro"
        )

        # # Calculate confidence intervals
        # confidence_interval_24 = 1.96 * std / np.sqrt(len(classes_before_24))
        # confidence_interval_48 = 1.96 * std / np.sqrt(len(classes_before_48))

        # Save results
        df_score_record.loc[station] = [
            len(preds_ai),
            mean_ai,
            std_ai,
            f1_ai_before_24,
            f1_ai_after_24,
            f1_ai_before_48,
            f1_ai_after_48,
            f1_astro_before_24,
            f1_astro_after_24,
            f1_astro_before_48,
            f1_astro_after_48,
        ]
        print(f"Macro F1 score before correction (24 hours): {f1_ai_before_24}")
        print(f"Macro F1 score after correction (24 hours): {f1_ai_after_24}")
        print(f"Macro F1 score before correction (48 hours): {f1_ai_before_48}")
        print(f"Macro F1 score after correction (48 hours): {f1_ai_after_48}")
        print(
            f"Macro F1 score before correction (24 hours) astro: {f1_astro_before_24}"
        )
        print(f"Macro F1 score after correction (24 hours) astro: {f1_astro_after_24}")
        print(
            f"Macro F1 score before correction (48 hours) astro: {f1_astro_before_48}"
        )
        print(f"Macro F1 score after correction (48 hours) astro: {f1_astro_after_48}")

        # Save results with confidence intervals
        results = pd.DataFrame(
            {
                "preds": preds_ai,
                "corrected_preds": corrected_preds_ai,
                "gts": gts,
                "biases": biases_ai,
                "std": std_ai,
            }
        )

        results.to_csv(f"{csv_save_path}/{station}_correction_results.csv", index=False)

    df_score_record.to_csv(
        f"{csv_save_path}/modification_results_summary.csv", index=True
    )
