# D4: веб-источники (дата доступа 2026-12-04)

[English version](d4-userspace-links.md)

> Архивный документ. Первоисточник: Z:\proshivka\isledovania\2026-12-04-video-playback\d4-userspace\LINKS.md.


## V4L2 / ядро
- Stateful decoder API: https://docs.kernel.org/userspace-api/media/v4l/dev-decoder.html
  (OUTPUT = сжатый поток, CAPTURE = NV12-класс; V4L2_EVENT_SRC_CH_RESOLUTION; drain через V4L2_DEC_CMD_STOP + V4L2_BUF_FLAG_LAST; seek = STREAMOFF/STREAMON только OUTPUT; mmap CAPTURE-буферов разрешён)
- Stateless (для сравнения): https://docs.kernel.org/userspace-api/media/v4l/dev-stateless-decoder.html

## GStreamer
- v4l2h264dec (stateful, плагин video4linux2 в gst-plugins-good; в bookworm armel 1.22.0-5+deb12u3):
  https://gstreamer.freedesktop.org/documentation/video4linux2/v4l2h264dec.html
- v4l2h264sldec (stateless, плагин v4l2codecs в gst-plugins-bad):
  https://gstreamer.freedesktop.org/documentation/v4l2codecs/v4l2slh264dec.html
- Обзор stateless-декодеров (доклад OSS Korea): https://hosted-files.sched.co/osskorea2026/6c/v4l2_stateless_decoder_en.pdf
- kmssink (gst-plugins-bad, плагин kms; в bookworm armel есть, пакет зависит от libdrm2):
  https://gstreamer.freedesktop.org/documentation/kms/kmssink.html
- GStreamer 1.22 (улучшенная поддержка hw-декодеров): https://www.collabora.com/news-and-blog/news-and-events/gstreamer-122-bigger-better.html

## mpv / ffmpeg
- mpv manual (vo=drm "Does not support hardware acceleration", vo=x11 fallback, hwdec drm/drm-copy требуют vo=gpu):
  https://mpv.io/manual/stable/
- mpv vo.rst (master): https://raw.githubusercontent.com/mpv-player/mpv/master/DOCS/man/vo.rst
- v4l2m2m-copy работает без EGL (копирует кадры в RAM): https://docs.radxa.com/en/dragon/q8b/system-config/mpv
- Пример проблем v4l2m2m+X11: https://github.com/mpv-player/mpv/issues/8552
- ffmpeg 5.1.9 configure: v4l2_m2m в HWACCEL_AUTODETECT_LIBRARY_LIST (сборится по умолчанию при наличии linux/videodev2.h; v4l2_m2m_deps="linux_videodev2_h sem_timedwait"):
  https://raw.githubusercontent.com/FFmpeg/FFmpeg/n5.1.9/configure
- aac_fixed (целочисленный декодер AAC) и opus (нативный, fixed-point) — тот же configure.
- NEON-пробелы h264 на ARMv7 (пример медленного чистого C-пути): https://code.ffmpeg.org/FFmpeg/FFmpeg/issues/24871
- HWAccelIntro: https://trac.ffmpeg.org/wiki/HWAccelIntro

## WebKitGTK / веб-медиа
- MSE в WebKitGTK (upstreaming 2.18-2.20): https://eocanha.org/blog/2017/03/20/media-source-extensions-upstreaming-from-wpe-to-webkitgtk
- EME на GStreamer-портах: https://blogs.igalia.com/xrcalvar/2020/09/02/serious-encrypted-media-extensions-on-gstreamer-based-webkit-ports

## Debian bookworm armel (проверено packages.debian.org 2026-12-04)
- mpv 0.35.1-4: https://packages.debian.org/bookworm/armel/mpv
- ffmpeg 5.1.9: https://packages.debian.org/bookworm/armel/ffmpeg
- yt-dlp 2023.03.04-1 (arch all): https://packages.debian.org/bookworm/yt-dlp
- gstreamer1.0-plugins-good 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-good
- gstreamer1.0-plugins-base 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-base
- gstreamer1.0-plugins-bad 1.22.0 (kmssink, dep libdrm2): https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-bad
- gstreamer1.0-libav 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-libav
- libdrm2 2.4.114: https://packages.debian.org/bookworm/armel/libdrm2
- weston 10.0.1-1: https://packages.debian.org/bookworm/armel/weston
- libwebkit2gtk-4.1-0 2.50.6 (armel; депендит gstreamer base+good, рекомендует bad+libav):
  https://packages.debian.org/bookworm/armel/libwebkit2gtk-4.1-0
- quickjs — в bookworm НЕТ («Package not available»): https://packages.debian.org/bookworm/quickjs

## yt-dlp и JS-рантайм
- README (yt-dlp-ejs «Required for full YouTube support»; рантаймы deno/node/quickjs/bun, по умолчанию только deno):
  https://raw.githubusercontent.com/yt-dlp/yt-dlp/master/README.md
- EJS wiki (EJS заменил jsinterp и PhantomJS, для YouTube они больше не используются):
  https://github.com/yt-dlp/yt-dlp/wiki/EJS
- Релизы (последний 2026.11.23): https://github.com/yt-dlp/yt-dlp/releases

## Invidious / Piped (состояние 2026)
- Список публичных инстансов сократился до ~3; проект рекомендует self-hosting: https://docs.invidious.io/instances
- «Is Piped dead? Answer: yes»: https://github.com/TeamPiped/Piped/issues/4257

## Производительность аналогов (YouTube/CPU)
- Pi 4 2GB: 480p стабильно, 720p60 лаги, h264ify 360p/480p без лагов:
  https://forums.raspberrypi.com/viewtopic.php?t=380965
- Pi 3 chromium choppy, лечится h264ify: https://raspberrypi.stackexchange.com/questions/50337/youtube-video-choppy-while-playing-on-my-pi-3-browser
- Pi 2 hw 720p-кастинг обсуждение: https://www.reddit.com/r/raspberry_pi/comments/td77rd/cast_youtube_to_pi_2_with_hw_accelerated_720p
- Pi 4 firmware: софт H.264 720p ~243 fps (4xA72+NEON) — опорная точка пересчёта:
  https://github.com/raspberrypi/firmware/issues/1238
- Браузеры на Pi: https://community.element14.com/products/raspberry-pi/b/blog/posts/your-browser-is-slowing-you-down-raspberry-pi-browsers-finding-the-best-performance-on-32bit-and-64bit-raspberry-pi-os

## Классы CPU
- https://en.wikipedia.org/wiki/ARM_Cortex-A7 (1,9 DMIPS/MHz)
- https://en.wikipedia.org/wiki/ARM11 (нет NEON, Pi 1/Zero)
- https://en.wikipedia.org/wiki/Raspberry_Pi_2 (4xA7@900, NEON)
