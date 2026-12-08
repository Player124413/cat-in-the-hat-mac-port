# Downloads for the upscaling toolchain

Everything was downloaded on 2026-11-24 to this machine only. Model files live in
`tools/upscale/models/<id>/` and the Python environment in `tools/upscale/.venv/`;
both are git-ignored. No game image was sent anywhere.

## Python environment (PyPI, via pip into `tools/upscale/.venv`)

Interpreter: Homebrew `python@3.12` (3.12.16), already installed. Venv size on disk: 816 MB.

| Package | Version | Licence | Why |
|---|---|---|---|
| torch | 2.15.0 | BSD-3-Clause | Inference, MPS (Metal) backend |
| torchvision | 0.29.2 | BSD-3-Clause | Pulled in for spandrel's architectures |
| spandrel | 0.4.2 | MIT | chaiNNer's model loader: detects the architecture from the weights |
| safetensors | 0.8.0 | Apache-2.0 | Loading/saving weights without pickle |
| pillow | 13.0.0 | MIT-CMU (HPND) | PNG/DDS (BCn) decode and encode |
| numpy | 2.5.5 | BSD-3-Clause | Image arrays |
| einops, sympy, networkx, jinja2, filelock, fsspec, mpmath, typing_extensions, MarkupSafe, setuptools | (see `pip freeze`) | permissive | Dependencies of the above |

Reproduce: `/opt/homebrew/bin/python3.12 -m venv tools/upscale/.venv && tools/upscale/.venv/bin/pip install torch torchvision spandrel safetensors pillow numpy`
(pip verifies wheel hashes against PyPI's index.)

## Model selection source

Candidates and their expected sha256 values were taken from OpenModelDB's own metadata
repository, `https://github.com/OpenModelDB/open-model-database` (commit
`5a35f802749699031d5cbb6ea660b989ebd3ac3d`, 2026-11-08), files `data/models/<omdb-id>.json`.
The clone was a temporary read-only copy in the session scratchpad, not kept.
Each file below was downloaded from the URL that OpenModelDB lists for it (the model
author's GitHub release or Hugging Face repository) and its sha256 compared with the
value OpenModelDB records. All ten matched. `fetch_models.sh` repeats the whole process.

Models shipped as `.pth` (pickle) were converted once to `.safetensors` by
`convert_model.py`, which uses `torch.load(weights_only=True)` (tensors and plain
containers only; any other pickled object is refused) in a separate `python -I`
process. The upscaler only loads `.safetensors`.

## Models

| id | OpenModelDB id | Author | Arch | Licence | Download URL | Downloaded file, bytes | sha256 of download (= OpenModelDB value) |
|---|---|---|---|---|---|---|---|
| pbrify-v4 | 4x-PBRify-UpscalerV4 | Kim2091 | DAT2 | CC0-1.0 | https://github.com/Kim2091/Kim2091-Models/releases/download/4x-PBRify_UpscalerV4/4x-PBRify_UpscalerV4.pth | 140,345,646 | 82db39e31e01da6816a9814c0553a8dcdb7bd2d655353e67075c9295068cb789 |
| pbrify-rplksrd-v3 | 4x-PBRify-RPLKSRd-V3 | Kim2091 | RealPLKSR (DySample) | CC0-1.0 | https://github.com/Kim2091/Kim2091-Models/releases/download/4x-PBRify_RPLKSRd_V3/4x-PBRify_RPLKSRd_V3.pth | 29,717,038 | 1325a08842ebfc18aea90e71594aa9b9e82b9c7e16321dccf5b757884a22daf1 |
| gtav-rgt-s | 4x-Textures-GTAV-rgt-s | Helaman (Phhofm) | RGT-S | CC-BY-4.0 | https://github.com/Phhofm/models/releases/download/4xTextures_GTAV_rgt-s/4xTextures_GTAV_rgt-s.safetensors | 135,601,676 | 11ae0fdafe0c7cef12b0be71761fd03c6319c787ca678a9120df59e2d66e5607 |
| gtav-rgt-s-dither | 4x-Textures-GTAV-rgt-s-dither | Helaman (Phhofm) | RGT-S | CC-BY-4.0 | https://github.com/Phhofm/models/releases/download/4xTextures_GTAV_rgt-s_dither/4xTextures_GTAV_rgt-s_dither.safetensors | 135,601,676 | ef850c4fd1d1ab81eb8cf63a0e11c62adfead07ec3a34f81675e986e76800f3f |
| remacri | 4x-Remacri | Foolhardy | ESRGAN | CC-BY-NC-SA-4.0 | https://huggingface.co/FacehugmanIII/4x_foolhardy_Remacri/resolve/main/4x_foolhardy_Remacri.pth | 67,025,055 | e1a73bd89c2da1ae494774746398689048b5a892bd9653e146713f9df8bca86a |
| ultrasharp | 4x-UltraSharp | Kim2091 | ESRGAN | CC-BY-NC-SA-4.0 | https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth (author's Hugging Face repo; OpenModelDB lists a Mega folder, but the file's sha256 matches OpenModelDB's value) | 66,961,958 | a5812231fc936b42af08a5edba784195495d303d5b3248c24489ef0c4021fe01 |
| ultrasharp-v2 | 4x-UltraSharpV2 | Kim2091 | DAT2 | CC-BY-NC-SA-4.0 | https://huggingface.co/Kim2091/UltraSharpV2/resolve/main/4x-UltraSharpV2.safetensors | 139,792,588 | 2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7 |
| realesrgan-x4plus | 4x-realesrgan-x4plus | xinntao | ESRGAN | BSD-3-Clause | https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth | 67,040,989 | 4fa0d38905f75ac06eb49a7951b426670021be3018265fd191d2125df9d682f1 |
| realesrgan-anime6b | 4x-realesrgan-x4plus-anime-6b | xinntao | ESRGAN (6 blocks) | BSD-3-Clause | https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth | 17,938,799 | f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da |
| nomos8ksc | 4x-Nomos8kSC | Helaman (Phhofm) | ESRGAN | CC-BY-4.0 | https://github.com/Phhofm/models/raw/main/4xNomos8kSC/4xNomos8kSC.pth | 67,010,245 | 07a7ccd6443d012d528999cd77e40c7d265aaf1f656c499b37936e49603a0b1d |

Total downloaded: about 0.87 GB; `models/` holds downloads plus converted copies, 1.7 GB.

Converted files the upscaler actually loads (`models/<id>/<id>.safetensors`):

| id | bytes | sha256 |
|---|---|---|
| pbrify-v4 | 139,792,588 | 888fde59a6fd7877fe086ec2318e37e7689fa43b80fef324005d78a6844079fa |
| pbrify-rplksrd-v3 | 29,641,748 | fd97ee3fe24f08b4bf9b09bfa6aaa4328320019f97fa250241e6b0441d105371 |
| gtav-rgt-s | 135,601,676 | 11ae0fdafe0c7cef12b0be71761fd03c6319c787ca678a9120df59e2d66e5607 (copied, not converted) |
| gtav-rgt-s-dither | 135,601,676 | ef850c4fd1d1ab81eb8cf63a0e11c62adfead07ec3a34f81675e986e76800f3f (copied) |
| remacri | 66,864,028 | ac3e6cc5b5740c308e7f1f484da7030ae5bd0c1d33433cffcefc42e03704a036 |
| ultrasharp | 66,864,028 | 36a340b5509b699d2c06cb445ddc1d3d39199ac734d889ed6d7915f60e05bcbc |
| ultrasharp-v2 | 139,792,588 | 2b5db674aa8f3864a696dccd1d07d7cc0500fbf220f35044cd30eee9a7f971a7 (copied) |
| realesrgan-x4plus | 66,857,836 | 37f9a931c215f040aa6d50f711f2cb115f713c46df1d0d6469a8bd7bfe9a60bb |
| realesrgan-anime6b | 17,888,780 | 727b0c83e618a9d1b905e7ec32367d7c3e7554bb6506d84ecd85f8d82b5c14dc |
| nomos8ksc | 66,864,028 | ad1aec73082d728adfccd1a520eb3617db5a1c87bc6d13a5d7c57d3f8c7c0780 |

## Licences and what they mean here

This project is private and its output is game-derived, so it is never published.
Under that use every model above is allowed. If anything were ever shared:

- **CC0-1.0** (both PBRify models): no conditions at all.
- **BSD-3-Clause** (Real-ESRGAN): keep the notice if the model itself is redistributed; no condition on outputs.
- **CC-BY-4.0** (GTAV rgt-s, Nomos8kSC): credit the author if the model is redistributed; credit on outputs is courtesy, not clearly required.
- **CC-BY-NC-SA-4.0** (Remacri, UltraSharp, UltraSharpV2): **non-commercial only**. Whether the licence's
  terms reach images made with the model is not settled, so treat outputs from these three conservatively:
  no commercial use, and assume NC-SA terms if they were ever shared. Prefer the CC0 / CC-BY / BSD models for
  anything that might leave this machine.

## Considered, not downloaded

- 4x-UltraSharp via Mega, 4x-AnimeSharp (Mega), 4x-FSDedither (Google Drive), 4x-HDCube2/3, 4x-TextureDAT2-otf:
  either hosted only on sites that need an interactive browser step, or overlapping a chosen model.
- chaiNNer (GUI app): not needed; spandrel is the same loader chaiNNer uses, scriptable from the shell.
