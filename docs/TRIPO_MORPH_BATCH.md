# Tripo 角色首批表情键

本批适配使用 `assets/character/tripo/lumen-tripo.blend`，生成独立文件 `assets/character/tripo/lumen-tripo-morph-batch.blend`。源角色文件不会被覆盖。

## 当前覆盖

- 挑眉：`eyebrow_up_L`、`eyebrow_up_R`
- 闭眼与微笑：`eye_close`、`mouth_smile_1`、`eye_wink_1_L`、`eye_wink_1_R`
- 元音：`mouth_a`、`mouth_i`、`mouth_u`、`mouth_e`、`mouth_o`
- VRChat 口型：`vrc.v_sil`、`vrc.v_aa`、`vrc.v_ou`、`vrc.v_ih`、`vrc.v_e`、`vrc.v_th`、`vrc.v_nn`、`vrc.v_dd`、`vrc.v_kk`、`vrc.v_ff`、`vrc.v_ch`、`vrc.v_rr`、`vrc.v_ss`
- 其他预览键：`sp_cheek`、`sp_tear_default`、`sp_tear_cool`、`eye_star`、`eye_heart`

总计 29 个键。脚本根据目标模型的空间位置与 `Head` 顶点组，在该角色自己的网格上做局部位移；没有按参考脸顶点编号复制位移。首轮面部选区为 2,138 个顶点，脚本会检查未选区顶点没有被修改。

## 预览与验收状态

预览视频：`preview/tripo-expression-test.mp4`。

这版是动作块预览，不代表全部通道已经人工雕刻验收。Tripo 角色的脸、眼睛和嘴部来自同一个带贴图的密三角网格，当前没有独立眼球、牙齿、舌头或口腔内壁。`eye_close` 通过压缩贴图眼区实现收眼，预览可见收合，但尚未达到眼睑真实闭合；嘴部形变较轻，张口不形成真实口腔。泪滴、星眼和心眼当前也只是同一表面的几何近似，不会新增彩色贴花或独立泪滴几何。需要对这些键进行 Blender 中的人工逐项雕刻和视觉验收后，才能称为最终效果。

分支当前未包含 `assets/reference-face/channels.json` 和 `lumen-reference-face.blend`，因此本批名称按任务中明确列出的名称录入；其余未提供的正式通道名称没有猜测或批量生成。后续需要用参考资产完成双模型对照，并按正式表核验完整 112 通道。

## 重建

在仓库根目录运行：

```powershell
& 'D:\Blender\blender-4.5.0-windows-x64\blender.exe' -b assets\character\tripo\lumen-tripo.blend --python tools\create_tripo_morph_batch.py -- (Join-Path (Get-Location).Path 'assets\character\tripo')
```

Blender 4.5.0 会提示源文件由更新的小版本生成。本脚本另存工作副本，不写回原始 `.blend`。
