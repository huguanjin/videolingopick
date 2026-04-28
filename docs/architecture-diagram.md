%% VideoLingo 系统架构图

flowchart TD
    subgraph 核心处理流程
        A1[Step1: 视频下载] --> A2[Step2: 语音转录]
        A2 --> A3[Step3: 文本切分]
        A3 --> A4[Step4: 内容翻译]
        A4 --> A5[Step5: 字幕对齐]
        A5 --> A6[Step6: 时间线生成]
        A6 --> A7[Step7: 字幕合成]
        A7 --> A8[Step8: 音频任务生成]
        A8 --> A9[Step9: 参考音频提取]
        A9 --> A10[Step10: 音频生成]
        A10 --> A11[Step11: 音频合并]
        A11 --> A12[Step12: 最终合成]
    end

    subgraph 支持模块
        B1[配置管理] -->|config_utils.py| B2[密钥/参数加载]
        B1 -->|prompts_storage.py| B3[提示词管理]
        B1 -->|ask_gpt.py| B4[GPT接口交互]
        
        C1[批处理系统] -->|OneKeyBatch.bat| C2[自动化流程]
        C1 -->|batch_processor.py| C3[视频处理工具集]
        
        D1[第三方集成] -->|demucs/| D2[音轨分离]
        D1 -->|UVR5/| D3[背景音乐移除]
        D1 -->|GPT_SoVITS/| D4[语音合成]
        D1 -->|whisperX/| D5[增强版字幕生成]
    end

    style A1 fill:#f9f,stroke:#333
    style B1 fill:#ccf,stroke:#333
    style C1 fill:#cff,stroke:#333
    style D1 fill:#fcc,stroke:#333

    用户输入 --> A1
    A12 --> 最终输出
