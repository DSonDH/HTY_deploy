import numpy as np
import os
import torch

from typing import Union, List
from omegaconf import OmegaConf


def feedforward_one_batch(model: callable, batch_x: torch.tensor) -> List[torch.tensor]:
    """get result of each batch
    체크할 것 : model 입력자료로 x만 들어가는지 / x, y 둘 다 들어가는지
    """
    batch_x = batch_x.cuda()
    infer = model(batch_x)

    return infer  # pred.detach().cpu().numpy()


def save_model(epoch: int, lr: float, model: object, save_path: str) -> None:
    torch.save({"epoch": epoch, "lr": lr, "model": model.state_dict()}, save_path)
    print("saved model in ", save_path)


def load_model(model, file_name):
    if not os.path.exists(file_name):
        print(f"{file_name} do not exist!!! We cannot load that model\n\n")
        return

    with open(file_name, "rb") as f:
        checkpoint = torch.load(f, map_location=lambda storage, loc: storage)
        # print("This model was trained for {} epochs".format(checkpoint["epoch"]))
        model.load_state_dict(checkpoint["model"])
        epoch = checkpoint["epoch"]
        lr = checkpoint["lr"]
        # print("loaded the model...", file_name, "now lr:", lr, "now epoch:", epoch)
    return model, lr, epoch


def feedforward_one_batch(
    model: callable,
    batch_x: torch.tensor,
    fill_missing_modal: bool = False,
    accessory: dict = None,
) -> List[torch.tensor]:
    """get result of each batch
    체크할 것 : model 입력자료로 x만 들어가는지 / x, y 둘 다 들어가는지
    """
    # batch_x = batch_x.cuda()
    if fill_missing_modal:
        # 모든 모델 class에서 이런 인터페이스가 구현안되있을 수 있으므로
        # 여기서 분기하는게 맞는 설계인듯
        infer = model(batch_x, accessory)
    else:
        infer = model(batch_x)

    return infer  # pred.detach().cpu().numpy()


def get_evaluation_results_with_y(
    cfg: OmegaConf, model: callable, dataLoader: callable, flag: str = None
) -> torch.tensor:
    """설계노트:
    iteration 마다 detach(), cpu()호출하는게 병목이니깐 pre-allocation으로 한번에 가져오자!
    output크기가 크면 메모리 부족해서 다른 방안 마련해야 함.
    """
    assert flag == "val" or flag == "test", "flag should be val or test !"

    # number of total instances
    if cfg.on_debug:
        output_num_instances = cfg.debug_N_trial * dataLoader.batch_size
    else:
        if flag == "val":
            output_num_instances = len(dataLoader) * dataLoader.batch_size
        else:
            if dataLoader.drop_last:
                output_num_instances = len(dataLoader) * dataLoader.batch_size
            else:
                output_num_instances = len(dataLoader.dataset)

    output_concat = None
    y_concat = None
    accessories_concat = {}
    indices_concat = []

    model.eval()
    with torch.no_grad():
        idx = 0
        for batch_x_obs, batch_y, accessories, indices in dataLoader:
            accessories_concat.update(accessories)
            indices_concat.extend(indices.detach().cpu().numpy())

            if cfg.on_debug and idx == cfg.debug_N_trial:
                break

            if hasattr(cfg, "fill_missing_modal") and cfg.fill_missing_modal:
                if accessories == {}:
                    # FIXME: hardcoding... 왜 dataloader에서 accessories가 비어있는지 모르겠음
                    # 각각의 특징별로, 모든 시간 무결측인지
                    pairs = ~torch.isnan(batch_x_obs[0]).any(dim=0)
                    batch_x_obs[..., ~pairs] = 0  # nan있는 특징은 모든 시간에 대해서 0으로 덮어버림
                    accessories = {"pairs": pairs}
                    accessories_concat.update(accessories)

                pred = feedforward_one_batch(
                    model, batch_x_obs, fill_missing_modal=True, accessory=accessories
                )
            else:
                pred = feedforward_one_batch(model, batch_x_obs)

            if pred.ndim == 4:  # [bs x n_vars x num_patch x patch_len]
                if output_concat is None:
                    output_cat_size = [output_num_instances, *list(pred.size()[1:])]
                    output_concat = torch.empty(  # B x T x 1
                        output_cat_size, dtype=pred.dtype, device=pred.device
                    )
                    # detach: computation graph를 끊어서 gradient가 흘러들어가지 않게 함
                    # clone: 새로운 메모리 덩어리를 만듦 detach안하면 gradient계산에 영향 줄수도 있음
                    # detach().clone()이 clone().detach()보다 빠르다고 함
                    # https://hongl.tistory.com/363
                    y_concat = output_concat.detach().clone()

                output_concat[idx * pred.shape[0] : (idx + 1) * pred.shape[0], :] = pred
                y_concat[idx * pred.shape[0] : (idx + 1) * pred.shape[0], :] = (
                    model.y_ssl_oneBatch
                )

            elif pred.ndim == 3:  # B x T x C
                if output_concat is None:
                    output_cat_size = [
                        output_num_instances,
                        *list(pred.size()[1:]),
                    ]
                    output_concat = torch.empty(  # B x T x 1
                        output_cat_size, dtype=pred.dtype, device=pred.device
                    )

                    # FIXME output feature가 하나라는 가정
                    y_concat = torch.empty(  # B x T x 1
                        output_cat_size[:-1], dtype=pred.dtype, device=pred.device
                    )
                # pred_results.extend(pred.detach().cpu().numpy())
                # cpu로 변환하는게 병목임. 이를 수정하면 1/10로 시간 단축 가능!
                output_concat[idx * pred.shape[0] : (idx + 1) * pred.shape[0], :] = pred
                y_concat[idx * pred.shape[0] : (idx + 1) * pred.shape[0], :] = (
                    torch.Tensor(batch_y)
                )
            else:
                if cfg.is_clsfPretrain:
                    if output_concat is None:
                        output_cat_size = [output_num_instances, pred.size()[1]]
                        output_concat = torch.empty(  # B x C
                            output_cat_size, dtype=pred.dtype, device=pred.device
                        )
                        y_concat = torch.empty(  # B (label들이 1d로 쭉...)
                            output_cat_size[0], dtype=pred.dtype, device=pred.device
                        )
                    output_concat[
                        idx * pred.shape[0] : (idx + 1) * pred.shape[0], :
                    ] = pred
                    y_concat[idx * pred.shape[0] : (idx + 1) * pred.shape[0]] = (
                        torch.Tensor(batch_y)
                    )
                else:
                    raise ValueError("output shape is not valid !")

            idx += 1

    assert output_concat is not None, "no output extracted !"
    assert y_concat is not None, "no y extracted !"

    return output_concat, y_concat, accessories_concat, indices_concat

