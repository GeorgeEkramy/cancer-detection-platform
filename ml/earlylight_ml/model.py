"""One encoder, several answers: the class, where the lesion is, where the model looked, and a summary of
the picture that tells whether it is the kind of picture the model learned from."""

from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import nn
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0

# efficientnet_b0 stage number: its channels, at 1/4, 1/8, 1/16 and 1/32 of the picture's size
STAGES = {2: 24, 3: 40, 5: 112, 8: 1280}
# The stage whose texture statistics tell one kind of picture from another (see gate.py).
TEXTURE = 3


class Net(nn.Module):
    def __init__(self, classes: int, pretrained: bool = True, answers: int = 0):
        super().__init__()
        self.encoder = efficientnet_b0(
            weights=EfficientNet_B0_Weights.DEFAULT if pretrained else None
        ).features
        self.dropout = nn.Dropout(0.3)
        # Some checks also ask the patient a few questions: the numbers join what was seen in the picture.
        self.asked = nn.Sequential(nn.Linear(answers, 64), nn.SiLU()) if answers else None
        self.head = nn.Linear(STAGES[8] + (64 if answers else 0), classes)
        self.lateral = nn.ModuleDict({str(i): nn.Conv2d(channels, 64, 1) for i, channels in STAGES.items()})
        self.outline = nn.Sequential(nn.Conv2d(64, 64, 3, padding=1), nn.SiLU(), nn.Conv2d(64, 1, 1))
        # Kept inside the model so that the browser only has to pass pixels between 0 and 1.
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, images: torch.Tensor, answers: torch.Tensor | None = None) -> tuple[torch.Tensor, ...]:
        """images: (N, 1 or 3, H, W) in 0..1; answers: (N, answers) where the check asks questions.

        Returns class scores, outline, heat maps and texture.
        """
        x = (images.expand(-1, 3, -1, -1) - self.mean) / self.std
        maps = {}
        for number, stage in enumerate(self.encoder):
            x = stage(x)
            if number in STAGES:
                maps[number] = x
        seen = x.mean(dim=(2, 3))
        if self.asked is not None:
            seen = torch.cat([seen, self.asked(answers)], dim=1)
        scores = self.head(self.dropout(seen))
        joined = None
        for number in sorted(STAGES, reverse=True):  # from coarse to fine
            here = self.lateral[str(number)](maps[number])
            if joined is not None:
                here = here + F.interpolate(joined, size=here.shape[-2:], mode="nearest")
            joined = here
        outline = F.interpolate(
            self.outline(joined), size=images.shape[-2:], mode="bilinear", align_corners=False
        )
        heat = F.conv2d(x, self.head.weight[:, : STAGES[8], None, None])  # class activation map
        middle = maps[TEXTURE]
        mean = middle.mean(dim=(2, 3))
        spread = ((middle - mean[:, :, None, None]) ** 2).mean(dim=(2, 3)).clamp_min(1e-12).sqrt()
        return scores, outline, heat, torch.cat([mean, spread], dim=1)
