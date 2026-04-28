import streamlit as st
import os, sys
from core.st_utils.imports_and_utils import *
from core import *

# SET PATH
current_dir = os.path.dirname(os.path.abspath(__file__))
os.environ['PATH'] += os.pathsep + current_dir
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

st.set_page_config(page_title="VideoLingo", page_icon="docs/logo.svg")

SUB_VIDEO = "output/output_sub.mp4"
DUB_VIDEO = "output/output_dub.mp4"

def text_processing_section():
    st.header(t("b. Translate and Generate Subtitles"))
    with st.container(border=True):
        # 检查是否启用了广告移除
        ad_remove_enabled = load_key("ad_remove.enabled", False)
        ad_remove_step = "6.5. 广告片段检测与移除（如启用）<br>" if ad_remove_enabled else ""
        
        st.markdown(f"""
        <p style='font-size: 20px;'>
        {t("This stage includes the following steps:")}
        <p style='font-size: 20px;'>
            1. {t("WhisperX word-level transcription")}<br>
            2. {t("Sentence segmentation using NLP and LLM")}<br>
            3. {t("Summarization and multi-step translation")}<br>
            4. {t("Cutting and aligning long subtitles")}<br>
            5. {t("Generating timeline and subtitles")}<br>
            {ad_remove_step}6. {t("Merging subtitles into the video")}
        """, unsafe_allow_html=True)

        if not os.path.exists(SUB_VIDEO):
            if st.button(t("Start Processing Subtitles"), key="text_processing_button"):
                process_text()
                st.rerun()
        else:
            if load_key("burn_subtitles"):
                st.video(SUB_VIDEO)
            download_subtitle_zip_button(text=t("Download All Srt Files"))
            
            if st.button(t("Archive to 'history'"), key="cleanup_in_text_processing"):
                cleanup()
                st.rerun()
            return True

def process_text():
    with st.spinner(t("Using Whisper for transcription...")):
        _2_asr.transcribe()
    with st.spinner(t("Splitting long sentences...")):  
        _3_1_split_nlp.split_by_spacy()
        _3_2_split_meaning.split_sentences_by_meaning()
    with st.spinner(t("Summarizing and translating...")):
        _4_1_summarize.get_summary()
        if load_key("pause_before_translate"):
            input(t("⚠️ PAUSE_BEFORE_TRANSLATE. Go to `output/log/terminology.json` to edit terminology. Then press ENTER to continue..."))
        _4_2_translate.translate_all()
    with st.spinner(t("Processing and aligning subtitles...")): 
        _5_split_sub.split_for_sub_main()
        _6_gen_sub.align_timestamp_main()
    # 广告片段移除（如启用）
    if load_key("ad_remove.enabled", False):
        with st.spinner("检测并移除广告片段..."):
            step6_5_remove_ad_segments.remove_ad_segments_main()
    with st.spinner(t("Merging subtitles to video...")):
        _7_sub_into_vid.merge_subtitles_to_video()
    
    # 标题翻译（如启用）
    if load_key("title_translate.enabled", False):
        with st.spinner("正在翻译视频标题..."):
            try:
                step14_translate_title.translate_title_main()
            except Exception as e:
                st.warning(f"标题翻译失败（非致命错误）: {e}")
    
    st.success(t("Subtitle processing complete! 🎉"))
    st.balloons()

def audio_processing_section():
    st.header(t("c. Dubbing"))
    with st.container(border=True):
        st.markdown(f"""
        <p style='font-size: 20px;'>
        {t("This stage includes the following steps:")}
        <p style='font-size: 20px;'>
            1. {t("Generate audio tasks and chunks")}<br>
            2. {t("Extract reference audio")}<br>
            3. {t("Generate and merge audio files")}<br>
            4. {t("Merge final audio into video")}
        """, unsafe_allow_html=True)
        if not os.path.exists(DUB_VIDEO):
            if st.button(t("Start Audio Processing"), key="audio_processing_button"):
                process_audio()
                st.rerun()
        else:
            st.success(t("Audio processing is complete! You can check the audio files in the `output` folder."))
            if load_key("burn_subtitles"):
                st.video(DUB_VIDEO) 
            if st.button(t("Delete dubbing files"), key="delete_dubbing_files"):
                delete_dubbing_files()
                st.rerun()
            if st.button(t("Archive to 'history'"), key="cleanup_in_audio_processing"):
                cleanup()
                st.rerun()

def process_audio():
    with st.spinner(t("Generate audio tasks")): 
        _8_1_audio_task.gen_audio_task_main()
        _8_2_dub_chunks.gen_dub_chunks()
    with st.spinner(t("Extract refer audio")):
        _9_refer_audio.extract_refer_audio_main()
    with st.spinner(t("Generate all audio")):
        _10_gen_audio.gen_audio()
    with st.spinner(t("Merge full audio")):
        _11_merge_audio.merge_full_audio()
    with st.spinner(t("Merge dubbing to the video")):
        _12_dub_to_vid.merge_video_audio()
    
    st.success(t("Audio processing complete! 🎇"))
    st.balloons()

def watermark_section():
    """添加水印功能区块"""
    # 检查是否存在视频文件
    has_video = os.path.exists(DUB_VIDEO) or os.path.exists(SUB_VIDEO)
    
    if not has_video:
        return
    
    st.header("视频水印")
    with st.container(border=True):
        st.markdown("""
        <p style='font-size: 20px;'>
        为您的视频添加自定义水印。支持多行文本，每行将作为单独的水印显示。设置水印位置、大小、颜色和透明度。
        </p>
        """, unsafe_allow_html=True)
        
        # 从配置文件加载默认值
        from core.step13_add_watermark import load_watermark_config, save_watermark_config
        watermark_config = load_watermark_config()
        
        # 颜色名称到十六进制转换
        def color_name_to_hex(color_name):
            """将颜色名称转换为十六进制格式"""
            color_map = {
                'white': 'FFFFFF',
                'yellow': 'FFFF00',
                'black': '000000',
                'red': 'FF0000',
                'green': '00FF00',
                'blue': '0000FF',
                'cyan': '00FFFF',
                'magenta': 'FF00FF'
            }
            color_lower = color_name.lower().lstrip('#')
            # 如果已经是十六进制格式，直接返回
            if len(color_lower) == 6 and all(c in '0123456789abcdefABCDEF' for c in color_lower):
                return color_lower.upper()
            # 否则从映射表查找
            return color_map.get(color_lower, 'FFFFFF')
        
        # 使用session_state跟踪配置变化
        if 'watermark_text' not in st.session_state:
            st.session_state.watermark_text = watermark_config['text']
        if 'watermark_position' not in st.session_state:
            st.session_state.watermark_position = watermark_config['position']
        if 'watermark_fontsize' not in st.session_state:
            st.session_state.watermark_fontsize = watermark_config['fontsize']
        if 'watermark_opacity' not in st.session_state:
            st.session_state.watermark_opacity = watermark_config['opacity']
        if 'watermark_color' not in st.session_state:
            st.session_state.watermark_color = color_name_to_hex(watermark_config['font_color'])

        # 定义配置更改回调函数
        def on_text_change():
            save_watermark_config(
                st.session_state.watermark_text,
                st.session_state.watermark_position,
                st.session_state.watermark_fontsize,
                st.session_state.watermark_color,
                st.session_state.watermark_opacity
            )

        def on_position_change():
            st.session_state.watermark_position = st.session_state.position_select
            save_watermark_config(
                st.session_state.watermark_text,
                st.session_state.watermark_position,
                st.session_state.watermark_fontsize,
                st.session_state.watermark_color,
                st.session_state.watermark_opacity
            )

        def on_fontsize_change():
            st.session_state.watermark_fontsize = st.session_state.fontsize_slider
            save_watermark_config(
                st.session_state.watermark_text,
                st.session_state.watermark_position,
                st.session_state.watermark_fontsize,
                st.session_state.watermark_color,
                st.session_state.watermark_opacity
            )

        def on_opacity_change():
            st.session_state.watermark_opacity = st.session_state.opacity_slider
            save_watermark_config(
                st.session_state.watermark_text,
                st.session_state.watermark_position,
                st.session_state.watermark_fontsize,
                st.session_state.watermark_color,
                st.session_state.watermark_opacity
            )

        def on_color_change():
            st.session_state.watermark_color = st.session_state.color_picker.lstrip('#')
            save_watermark_config(
                st.session_state.watermark_text,
                st.session_state.watermark_position,
                st.session_state.watermark_fontsize,
                st.session_state.watermark_color,
                st.session_state.watermark_opacity
            )
        
        # 水印输入与设置，添加onChange回调
        watermark_text = st.text_area(
            "水印文字（支持多行）", 
            value=st.session_state.watermark_text,
            help="每行文本将作为独立的水印显示，空行将被忽略",
            height=100,
            key="watermark_text",
            on_change=on_text_change
        )
        
        col1, col2 = st.columns(2)
        with col1:
            position = st.selectbox(
                "水印位置",
                ["topcenter", "bottomright", "bottomleft", "topright", "topleft", "center"],
                index=["topcenter", "bottomright", "bottomleft", "topright", "topleft", "center"].index(st.session_state.watermark_position),
                format_func=lambda x: {
                    "topcenter": "置顶居中",
                    "bottomright": "右下角", 
                    "bottomleft": "左下角", 
                    "topright": "右上角", 
                    "topleft": "左上角", 
                    "center": "中心"
                }[x],
                key="position_select",
                on_change=on_position_change
            )
            fontsize = st.slider(
                "字体大小", 
                10, 72, 
                st.session_state.watermark_fontsize,
                key="fontsize_slider",
                on_change=on_fontsize_change
            )
        with col2:
            opacity = st.slider(
                "透明度", 
                0.1, 1.0, 
                st.session_state.watermark_opacity, 
                step=0.1,
                key="opacity_slider",
                on_change=on_opacity_change
            )
            color = st.color_picker(
                "字体颜色", 
                f"#{st.session_state.watermark_color}",
                key="color_picker",
                on_change=on_color_change
            )
        
        # 处理按钮
        if st.button("添加水印", key="add_watermark_button"):
            if not watermark_text.strip():
                st.error("请输入水印文字内容")
                return
            
            # 十六进制颜色转换为FFmpeg可用格式
            def hex_to_ffmpeg_color(hex_color):
                """将十六进制颜色转换为FFmpeg可用的格式"""
                hex_color = hex_color.lstrip('#').upper()
                # 常见颜色映射回名称（FFmpeg支持颜色名称）
                color_map = {
                    'FFFFFF': 'white',
                    'FFFF00': 'yellow',
                    '000000': 'black',
                    'FF0000': 'red',
                    '00FF00': 'green',
                    '0000FF': 'blue',
                    '00FFFF': 'cyan',
                    'FF00FF': 'magenta'
                }
                # 优先返回颜色名称，否则返回0x格式
                return color_map.get(hex_color, f'0x{hex_color}')
                
            with st.spinner("正在添加水印..."):
                from core.step13_add_watermark import watermark_main
                ffmpeg_color = hex_to_ffmpeg_color(st.session_state.watermark_color)
                output_videos = watermark_main(
                    watermark_text,
                    st.session_state.watermark_position,
                    st.session_state.watermark_fontsize,
                    ffmpeg_color,
                    st.session_state.watermark_opacity
                )
                if output_videos:
                    st.success(f"水印添加成功! 共处理了 {len(output_videos)} 个视频文件")
                    
                    # 为每个处理后的视频创建展示区域
                    for video_path in output_videos:
                        video_name = os.path.basename(video_path)
                        st.subheader(f"预览: {video_name}")
                        st.video(video_path)
                        
                        # 为每个视频提供下载按钮
                        with open(video_path, 'rb') as f:
                            video_bytes = f.read()
                        st.download_button(
                            label=f"下载 {video_name}",
                            data=video_bytes,
                            file_name=video_name,
                            mime="video/mp4",
                            key=f"download_{video_name}"  # 为每个按钮提供唯一的key
                        )
                        st.divider()  # 添加分隔线
                else:
                    st.error("添加水印失败，请查看控制台输出了解详情。")
def title_translate_section():
    """标题翻译功能区块"""
    if not load_key("title_translate.enabled", False):
        return
    
    st.header("📝 标题翻译")
    with st.container(border=True):
        st.markdown("""
        <p style='font-size: 20px;'>
        将YouTube视频原始英文标题翻译为适合B站的中文标题，自动生成多个风格版本供选择。
        </p>
        """, unsafe_allow_html=True)
        
        # 检查是否已有翻译结果
        title_json_path = os.path.join("output", "translated_titles.json")
        title_txt_path = os.path.join("output", "translated_titles.txt")
        
        if os.path.exists(title_json_path):
            import json
            with open(title_json_path, 'r', encoding='utf-8') as f:
                title_data = json.load(f)
            
            st.success(f"原始标题: **{title_data.get('original_title', '未知')}**")
            for item in title_data.get('translated_titles', []):
                st.info(f"**{item['version']}**：{item['title']}")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔄 重新翻译", key="retranslate_title"):
                    if os.path.exists(title_json_path):
                        os.remove(title_json_path)
                    if os.path.exists(title_txt_path):
                        os.remove(title_txt_path)
                    with st.spinner("正在重新翻译标题..."):
                        try:
                            step14_translate_title.translate_title_main()
                            st.rerun()
                        except Exception as e:
                            st.error(f"标题翻译失败: {e}")
            with col2:
                if os.path.exists(title_txt_path):
                    with open(title_txt_path, 'r', encoding='utf-8') as f:
                        st.download_button(
                            "📥 下载翻译结果",
                            data=f.read(),
                            file_name="translated_titles.txt",
                            mime="text/plain",
                            key="download_title_result"
                        )
        else:
            # 检查是否有原始标题文件
            original_file = os.path.join("output", "original_filenames.txt")
            if os.path.exists(original_file):
                if st.button("🚀 翻译视频标题", key="translate_title_button"):
                    with st.spinner("正在翻译视频标题..."):
                        try:
                            step14_translate_title.translate_title_main()
                            st.rerun()
                        except Exception as e:
                            st.error(f"标题翻译失败: {e}")
            else:
                st.info("请先下载视频，标题信息将自动从下载步骤中获取。")

def cover_gen_section():
    """封面生成功能区块"""
    if not load_key("cover_gen.enabled", False):
        return

    st.header("🖼️ 封面生成")
    with st.container(border=True):
        st.markdown("""
        <p style='font-size: 20px;'>
        基于原始封面图和翻译后的中文标题，自动生成B站风格的封面图片（16:9、4:3、3:4 三种比例）。
        </p>
        """, unsafe_allow_html=True)

        cover_json_path = os.path.join("output", "cover_results.json")

        if os.path.exists(cover_json_path):
            import json
            with open(cover_json_path, 'r', encoding='utf-8') as f:
                cover_data = json.load(f)

            st.success(f"使用标题: **{cover_data.get('chinese_title', '未知')}**")

            covers = cover_data.get('covers', {})
            cols = st.columns(3)
            ratio_labels = [("16:9", "横版封面"), ("4:3", "方形封面"), ("3:4", "竖版封面")]

            for i, (ratio, label) in enumerate(ratio_labels):
                with cols[i]:
                    cover_path = covers.get(ratio, "")
                    if cover_path and os.path.exists(cover_path):
                        st.image(cover_path, caption=f"{label} ({ratio})", use_column_width=True)
                        with open(cover_path, 'rb') as f:
                            img_bytes = f.read()
                        st.download_button(
                            label=f"📥 下载 {ratio}",
                            data=img_bytes,
                            file_name=os.path.basename(cover_path),
                            mime="image/png",
                            key=f"download_cover_{ratio.replace(':', '_')}"
                        )
                    else:
                        st.warning(f"{label} ({ratio}) 未生成")

            btn_cols = st.columns(2)
            with btn_cols[0]:
                # 只生成缺失的封面，已有的跳过
                missing = [r for r, label in ratio_labels if not (covers.get(r) and os.path.exists(covers.get(r, '')))]
                if missing:
                    if st.button(f"🔄 补全缺失封面 ({', '.join(missing)})", key="regen_cover_missing"):
                        # 删除 cover_results.json 以便重新写入完整记录
                        if os.path.exists(cover_json_path):
                            os.remove(cover_json_path)
                        with st.spinner(f"正在生成缺失封面 ({', '.join(missing)})..."):
                            try:
                                from core.step15_generate_cover import generate_cover_main
                                generate_cover_main()
                                st.rerun()
                            except Exception as e:
                                st.error(f"封面生成失败: {e}")
                else:
                    st.success("全部封面已生成完毕 ✅")
            with btn_cols[1]:
                if st.button("🗑️ 全部删除并重新生成", key="regen_cover_all"):
                    # 删除所有旧封面文件
                    for ratio_path in covers.values():
                        if ratio_path and os.path.exists(ratio_path):
                            os.remove(ratio_path)
                    if os.path.exists(cover_json_path):
                        os.remove(cover_json_path)
                    with st.spinner("正在重新生成全部封面..."):
                        try:
                            from core.step15_generate_cover import generate_cover_main
                            generate_cover_main()
                            st.rerun()
                        except Exception as e:
                            st.error(f"封面生成失败: {e}")
        else:
            # 检查前置条件
            has_thumbnail = False
            has_title = os.path.exists(os.path.join("output", "translated_titles.json"))
            for ext in ('*.jpg', '*.jpeg', '*.png', '*.webp'):
                import glob
                matches = glob.glob(os.path.join("output", ext))
                matches = [m for m in matches if os.path.basename(m) not in ('cover_16_9.png', 'cover_4_3.png', 'cover_3_4.png')]
                if matches:
                    has_thumbnail = True
                    break

            if has_thumbnail and has_title:
                if st.button("🚀 生成封面图片", key="gen_cover_button"):
                    with st.spinner("正在生成封面图片（共3张，可能需要1-2分钟）..."):
                        try:
                            from core.step15_generate_cover import generate_cover_main
                            generate_cover_main()
                            st.rerun()
                        except Exception as e:
                            st.error(f"封面生成失败: {e}")
            elif not has_thumbnail:
                st.info("请先下载视频，封面图片将自动从下载步骤中获取。")
            elif not has_title:
                st.info("请先翻译标题，封面生成需要使用翻译后的中文标题。")

def main():
    logo_col, _ = st.columns([1,1])
    with logo_col:
        st.image("docs/logo.png", use_column_width=True)
    st.markdown(button_style, unsafe_allow_html=True)
    welcome_text = t("Hello, welcome to VideoLingo. If you encounter any issues, feel free to get instant answers with our Free QA Agent <a href=\"https://share.fastgpt.in/chat/share?shareId=066w11n3r9aq6879r4z0v9rh\" target=\"_blank\">here</a>! You can also try out our SaaS website at <a href=\"https://videolingo.io\" target=\"_blank\">videolingo.io</a> for free!")
    st.markdown(f"<p style='font-size: 20px; color: #808080;'>{welcome_text}</p>", unsafe_allow_html=True)
    # add settings
    with st.sidebar:
        page_setting()
        st.markdown(give_star_button, unsafe_allow_html=True)
    download_video_section()
    text_processing_section()
    audio_processing_section()
    title_translate_section()  # 标题翻译功能区块
    cover_gen_section()        # 封面生成功能区块
    watermark_section()  # 添加水印功能区块

if __name__ == "__main__":
    main()
