from typing import Union, List
import os
import torch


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

