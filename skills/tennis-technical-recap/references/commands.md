# 安装及运行

这是纯本地 Skill 包。解压后确认顶层文件夹名为 tennis-technical-recap，将整个文件夹放在当前 Codex/Agent 的技能目录（Codex 个人通常为 $CODEX_HOME/skills 或 ~/.codex/skills，项目级通常为 .agents/skills），不要只复制 SKILL.md。若客户端提供 Skill 导入，按它当前正式入口操作；复制到云电脑不会写到个人 Mac 或发布到在线账号。本文无安装器、网络请求、商用模型登录或自动开始任务。

**依赖：** Python 3.10+、FFmpeg（ffmpeg 和 ffprobe、libx264/AAC）。无标注的核心仅用标准库；定格脚位标注用 Pillow；可选动态图解需要 Pillow 与 NumPy，以及自己合法安装的支持简体中文的字体（Windows、macOS 或 Linux 用显式字体路径）。需要时由使用者在自己的环境选择安装；脚本不会下载安装任何软件。

以下从技能目录执行，文件放工作目录常规可写路径，不放进技能 ZIP：

    python3 scripts/tennis_recap.py probe /your/source.mp4
    python3 scripts/tennis_recap.py still /your/source.mp4 08:44.000 /your/check.png
    python3 scripts/tennis_recap.py validate /your/plan.json
    python3 scripts/tennis_recap.py render /your/plan.json /your/recap.mp4
    python3 scripts/tennis_recap.py qa /your/recap.mp4 --seconds 60 --fps 30
    python3 tests/smoke_test.py

复制 [计划模板](../assets/recap-plan.json) 到你的项目；填上 probe 返回的源文件 SHA-256/长，逐条替换所有演示时间、证据、音轨。相对素材路径相对 JSON 所在目录，绝对路径亦可。命令行可用 --source 指定同一授权文件，仍比对已填指纹。须手工核对真实镜头，时长合计且每段以目标帧率量化。生产默认不允许没有实际旁白的成片；purpose=smoke 仅给测试，不作客户交付捷径。

画布偶数像素，1:1、竖幅或宽幅由交付决定。脚本默认比例保留整画面、剩余黑边；谨慎裁切需在锁定新镜头坐标、比赛比分和脚位后另做。实拍图标 coords 都以未裁原幅0..1表示，只允许在定格贴静态线；marks 形式可为 {"style":"foot","at":[0.40,0.84]} 或 {"style":"direction","at":[0.31,0.79],"to":[0.44,0.79]}；图注“移动方向，不是球路”可在独立字幕或显性旁白交代。show_marks_after 只控制显示，不代替真实球路。点必须基于可见站位；影子、遮挡处不能人工补测。

**混音。** narration 每条用 file、at、source_in、duration、gain_db；实际本地分句 WAV 的语气和停顿应已确认。court_audio 用同样时长字段、gain_db，音源固定同一真实原片；每窗额外写 evidence，sync:true 让程序检查同速镜内的时钟对应关系。近场人声盖住主旁白时选择不同的已核实短窗，别做冒充同帧的“配音”原声。盯 qa.json 的超1秒静音提示和峰值，再完整试听，不把合法留白当故障。片头/尾和每次换景用 still 留实图。先不硬压缩成片到不可读。

**外挂字幕。** 将实际已校时的 JSON 片段数组（例见 [字幕模板](../assets/captions-template.json)）交给：

    python3 scripts/write_srt.py /your/captions.json /your/recap.srt --seconds 60

如明确请求烧录，使用自己的 CJK 字体及 FFmpeg 带 libass 的 subtitles 滤镜，位置和遮挡应重新验收。外挂字幕总是可选交付，不称渲染文件已带字幕。检查全片而非只看开头。

**可选 V2 图解。** 可先出一张联系图再生成25秒，生成文件是一条本地手工数学动画，不是 AI 比赛视频。设置本机字体路径，例如（按平台改这个示例路径）：

    python3 scripts/recovery_diagram.py /your/compare.jpg --contact --font /your/CJK-Regular.otf
    python3 scripts/recovery_diagram.py /your/compare.mp4 --font /your/CJK-Regular.otf
    python3 scripts/recovery_diagram.py /your/schematic.png --frame 18.5 --font /your/CJK-Regular.otf

按需加 --bold-font；已知 TTC 子字体不对时可加 --font-index。图上内嵌中文示意披露，完整查看是否豆腐字。把视频作为计划的 {"id":"diagram","type":"diagram","duration":25,"file":"compare.mp4","disclosure":"战术示意｜非实测球路","evidence":"同一假想对手位置及两条示意方向；比较两个回位站点。"}，不是给实拍叠造一条球迹。根据实际课题控制动画与解说衔接，V1不必调用它。

**归档和回滚。** 输出默认不重命名/覆盖已有文件；新版本用新文件名。留原工单、证据表、字幕源和 QC。不要把任意输入片、原声或用户授权范围之外的剧照打包进 Skill。给同项目交付只用经授权附件或私人文件；不暗中上传别处。
