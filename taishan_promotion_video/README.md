# 台山，见一面 · 家书篇

「走进看看」四个字伴着墨弧浮现在宣纸上。墨迹渐渐显出石花山的花岗岩。邮戳引出新宁铁路老照片，尾声回到纸面，墨弧收成一枚朱红的台山印记。

成片为 46 秒横版，1920 × 1080，30 fps，Rec.709，48 kHz 双声道，无旁白。发布时请附上 `credits.md` 前半部分的素材署名与许可链接。单独分享音乐也请保留钢琴采样署名。

[下载成片（MP4）](https://github.com/DravenALG/Draven-Playroom/releases/download/taishan-v1.0/Taishan_final.mp4) · [分镜对照](deliverables/Taishan_final_storyboard.jpg) · [下载母版、工程与配乐](https://github.com/DravenALG/Draven-Playroom/releases/tag/taishan-v1.0) · [影像与声音署名](credits.md)

![开场「走进看看」与纸面墨弧](deliverables/Taishan_final_opening.jpg)

## 结构与选材

分镜表按 30 fps 从零开始计数，结束帧不计入当前镜头。每组前 42 帧是超微距，后 60 帧是弧内影像。后段开头的 6 帧按纸张纹理逐渐显影。实景照片经过艺术调色，版画中的人物与建筑属于艺术想象。原始图片和采样与项目一起保存，重渲染无需连接生成服务。

| 时间（秒） | 起始帧 | 弧顶名称 | 超微距 | 显影画面 |
|---|---:|---|---|---|
| 0–3.4 | 0 | 走进看看 | 纸上起墨 | 笔迹衔接山石 |
| 3.4–6.8 | 102 | 石花山 | 花岗岩与蕨叶 | 山水亭桥版画 |
| 6.8–10.2 | 204 | 台城步行街 | 灯泡与拱门 | 街市实景 |
| 10.2–13.6 | 306 | 台山一中 | 彩色圆窗 | 校舍版画 |
| 13.6–17.0 | 408 | 梅家大院 | 灰塑 | 大院实景 |
| 17.0–20.4 | 510 | 上川岛 | 渔船缆绳 | 海岸实景 |
| 20.4–23.8 | 612 | 下川岛 | 青椰与水珠 | 海湾版画 |
| 23.8–27.2 | 714 | 台山黄鳝饭 | 砂锅煲沿 | 揭煲版画 |
| 27.2–30.6 | 816 | 汶村五味鹅 | 鹅皮与酱汁 | 食档版画 |
| 30.6–34.0 | 918 | 台山生蚝 | 蚝壳 | 采蚝版画 |
| 34.0–37.4 | 1020 | 排球之乡 | 排球表皮 | 排球版画 |
| 37.4–40.8 | 1122 | 华侨之乡 | 侨批邮戳 | 新宁铁路历史照片 |
| 40.8–46.0 | 1224 | 片尾 | 见字如面，还是想见你一面。 | 43.6 秒落印 |

## 重渲染

克隆仓库后进入 `taishan_promotion_video/`，或进入独立工程包解压后的 `Taishan/` 目录，执行以下命令。若工作区已有本项目的虚拟环境，可直接从第三条开始。制作环境为 Linux、Python 3.11、FFmpeg 与 FFprobe 4.4.2。FFmpeg 需包含 libx264、prores_ks 和 prores_metadata。建议预留约 8 GB 可用空间。

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements-edit.txt
.venv/bin/python src/render.py board
JOBS=4 .venv/bin/python src/render.py frames
.venv/bin/python src/render.py encode
.venv/bin/python src/preview.py
.venv/bin/python src/verify.py
```

- 成片、封面、双列分镜和精简预览在 `deliverables/`，帧缓存默认在 `build/frames/`，另可用环境变量 TS_OUTPUT 和 TS_FRAMES 指定。内存较小时将 JOBS 改成 1 或 2。
- 在 `src/timeline.py` 修改文字和章节顺序。开场文案由 `INVITATION` 控制，单独重算开场可用 `REPLACE=1 .venv/bin/python src/render.py frames 0 102`。镜头与纸墨效果见 `src/film.py`。只改上川岛时，可用 `REPLACE=1 .venv/bin/python src/render.py frames 510 612` 重算该段。随后重新执行 encode、preview 和 verify。验证脚本对照交付时的章节名称和次序进行回归检查。
- 静态素材放在 `assets/`。实景与历史照片的原始来源、作者及 SHA-256 校验值见 photographs/sources.json。内置 OpenAI 图像生成工具所用的 16 组提示词见 design/prompts.json，键名与文件名对应。字体 OFL 许可证和钢琴采样说明均随附。
- 排球采用 Blender 镜头的前 42 帧。已附 `build/Studio.blend` 与 000–041 号渲染帧。可直接用 Blender 4.3 打开场景。重建场景时用 `uv pip install --python .venv/bin/python -r requirements.txt` 安装含 bpy 的依赖，执行 `FORCE_CPU=1 STUDIO_DIR=take2 .venv/bin/python src/studio.py`。从新生成的 60 帧中按需取前 42 帧替换原帧，再重算 1020 至 1061 帧及其后的 6 帧显影过渡。
- `build/music.wav` 是纯音乐，`build/soundtrack.wav` 是包含拟音的成片混音，两者均为 24 位 WAV。需要修改音乐时编辑并运行 `.venv/bin/python src/score.py`，再执行 encode 和 verify。音乐采用 Alexander Holm 的钢琴单音采样，古琴泛音、箫声与环境音使用程序合成。
- [版本发布页](https://github.com/DravenALG/Draven-Playroom/releases/tag/taishan-v1.0) 提供独立成片和解码检查记录。
