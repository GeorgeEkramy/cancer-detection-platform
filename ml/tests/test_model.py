import pytest

torch = pytest.importorskip(
    "torch"
)  # the training libraries are not installed where only the data is checked
pytest.importorskip("torchvision")

from earlylight_ml.model import Net  # noqa: E402
from earlylight_ml.train import augment, losses  # noqa: E402


def test_one_pass_gives_a_class_an_outline_and_a_heat_map():
    scores, outline, heat, features = Net(2, pretrained=False).eval()(torch.zeros(2, 1, 256, 256))
    assert scores.shape == (2, 2) and outline.shape == (2, 1, 256, 256) and heat.shape == (2, 2, 8, 8)
    assert features.shape == (2, 80)  # mean and spread of 40 channels


def test_outline_moves_with_the_picture():
    torch.manual_seed(1)
    picture = torch.zeros(4, 1, 64, 64)
    picture[:, :, 10:30, 20:50] = 1
    images, masks = augment(picture, picture.clone())
    assert ((images > 0.5) == (masks > 0.5)).float().mean() > 0.95


def test_a_picture_without_a_class_still_teaches_the_outline():
    scores, outline = torch.zeros(2, 2, requires_grad=True), torch.zeros(2, 1, 8, 8, requires_grad=True)
    classify, draw = losses(
        scores, outline, torch.tensor([-1, -1]), torch.zeros(2, 1, 8, 8), torch.tensor([True, True]), None
    )
    assert classify.item() == 0 and draw.item() > 0
