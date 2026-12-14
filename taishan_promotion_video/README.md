# 台山，见一面 · 家书篇

> 见字如面，还是想见你一面。

一条墨弧串起台山一中的圆窗、黄鳝饭的砂锅沿和侨批上的邮戳。11 个特写，写成一封来自广东台山的影像家书。

**46 秒 · 1080p · 30 fps · 无旁白**

[下载成片（MP4）](https://github.com/DravenALG/Draven-Playroom/releases/download/taishan-v1.0/Taishan_final.mp4) · [查看分镜](deliverables/Taishan_final_storyboard.jpg) · [母版、配乐与工程](https://github.com/DravenALG/Draven-Playroom/releases/tag/taishan-v1.0) · [素材署名](credits.md)

![开场，宣纸上的墨弧与「走进看看」](deliverables/Taishan_final_opening.jpg)

<details>
<summary>镜头设计与时间线</summary>

每个主题从 1.4 秒的微距特写开始，随后用 2 秒让照片或版画在弧内显影。

| 时间（秒） | 主题 | 画面 |
|---|---|---|
| 0–3.4 | 走进看看 | 墨迹化作山石 |
| 3.4–6.8 | 石花山 | 花岗岩与湖畔亭桥 |
| 6.8–10.2 | 台城步行街 | 灯带与骑楼 |
| 10.2–13.6 | 台山一中 | 彩窗与校舍 |
| 13.6–17.0 | 梅家大院 | 灰塑与广场 |
| 17.0–20.4 | 上川岛 | 渔船缆绳与海岸 |
| 20.4–23.8 | 下川岛 | 青椰与海湾 |
| 23.8–27.2 | 台山黄鳝饭 | 砂锅与柴火灶 |
| 27.2–30.6 | 汶村五味鹅 | 鹅皮与街头食档 |
| 30.6–34.0 | 台山生蚝 | 蚝壳与采蚝人 |
| 34.0–37.4 | 排球之乡 | 球面与扣球瞬间 |
| 37.4–40.8 | 华侨之乡 | 侨批与新宁铁路 |
| 40.8–46.0 | 见字如面 | 墨弧收成台山邮戳 |

</details>

<details>
<summary>在本地渲染</summary>

在 `taishan_promotion_video/` 目录下运行。工程已附音轨和排球动画帧。

- 环境需要 Linux、Python 3.11、uv、FFmpeg 和 FFprobe。建议预留 8 GB 空间。
- FFmpeg 需支持 `libx264`、`prores_ks` 和 `prores_metadata`。

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements-edit.txt
.venv/bin/python src/render.py board
JOBS=4 .venv/bin/python src/render.py frames
.venv/bin/python src/render.py encode
.venv/bin/python src/preview.py
.venv/bin/python src/verify.py
```

成片与预览图保存在 `deliverables/`，帧缓存保存在 `build/frames/`。

</details>

<details>
<summary>修改字幕、画面或配乐</summary>

- 在[时间线](src/timeline.py)中修改字幕和镜头顺序。开场文字由 `INVITATION` 控制。
- 在[合成脚本](src/film.py)中调整纸纹、墨弧和显影效果。排球场景见 [Studio.blend](build/Studio.blend)。
- 运行[配乐脚本](src/score.py)可生成纯音乐 `build/music.wav` 和带拟音的混音 `build/soundtrack.wav`。

如果已有完整的帧缓存，修改开场文字后只需重渲染片头，再编码全片。

```bash
REPLACE=1 .venv/bin/python src/render.py frames 0 102
.venv/bin/python src/render.py encode
```

改动文案或顺序后，请同步更新[检查脚本](src/verify.py)中的预期值。

</details>
