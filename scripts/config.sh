# What goes into the library, and why. Everything that isn't named here is off:
# FFmpeg is configured with --disable-everything and mpv with auto_features=disabled.

FFMPEG_ENABLE=(
  # Files only. The app fetches streams itself and feeds them to mpv.
  --enable-protocol=file

  # Containers the app plays: its own downloads (MP4), its merges (MKV), and
  # broadcast recordings (TS). The rest are subtitles beside the video.
  --enable-demuxer=matroska,mov,mpegts,ass,srt,webvtt

  # Splitting a stream into frames, one for each codec below.
  --enable-parser=h264,hevc,av1,vp9,aac,aac_latm,ac3,dca,flac,opus,vorbis,mpegaudio
  --enable-parser=mlp,dvdsub

  # Video. FFmpeg's own av1 only drives the graphics card; dav1d decodes without one.
  --enable-decoder=h264,hevc,av1,vp9,libdav1d --enable-libdav1d

  # Decoding on the graphics card.
  --enable-d3d11va
  --enable-hwaccel=h264_d3d11va,h264_d3d11va2,hevc_d3d11va,hevc_d3d11va2
  --enable-hwaccel=vp9_d3d11va,vp9_d3d11va2,av1_d3d11va,av1_d3d11va2

  # Sound found in anime releases. mp3float also covers MP2-era files through mpegaudio.
  --enable-decoder=aac,aac_latm,ac3,eac3,dca,truehd,mlp,flac,opus,vorbis,mp3float
  --enable-decoder=pcm_s16le,pcm_s24le,pcm_f32le

  # Subtitles inside the file: styled text, plain text and pictures.
  --enable-decoder=ass,ssa,subrip,srt,webvtt,movtext,pgssub,dvdsub

  # Compressed headers in MKV files.
  --enable-zlib

  # Bitstream filters the decoders above ask for.
  --enable-bsf=extract_extradata,h264_mp4toannexb,hevc_mp4toannexb,av1_frame_split
  --enable-bsf=vp9_superframe_split,aac_adtstoasc

  # A generated picture and sound, for the app's self-test and for this repo's tests.
  --enable-indev=lavfi --enable-filter=testsrc2,sine,anullsrc
  --enable-decoder=wrapped_avframe,rawvideo,pcm_s16le

  # What mpv builds its own sound and picture conversions from.
  --enable-filter=scale,format,aresample,aformat,anull,null,abuffer,abuffersink,buffer,buffersink
)

MPV_ENABLE=(
  -Dlibmpv=true -Dcplayer=false -Dgpl=false -Dbuild-date=false
  # Drawing with Direct3D 11, and compiling shaders for it (Anime4K's too).
  -Dd3d11=enabled -Dshaderc=enabled -Dspirv-cross=enabled
  # Decoding on the graphics card.
  -Dd3d-hwaccel=enabled
  # Sound output on Windows.
  -Dwasapi=enabled
  # Subtitle files that aren't UTF-8, such as Russian SRT in CP1251.
  -Diconv=enabled -Duchardet=enabled
  # Compressed MKV headers.
  -Dzlib=enabled
  # The lavfi test source.
  -Dlibavdevice=enabled
  # Threads of Windows itself, and faster picture code.
  -Dwin32-threads=enabled -Dvector=enabled
  # On by default in mpv, and not needed for Direct3D.
  -Dgl=disabled
  # Off, and named because a reader should not have to search for them:
  # mpv's own HTTP, loading of plugin DLLs, and Windows' media controls.
  -Dlibcurl=disabled -Dcplugins=disabled -Dwin32-smtc=disabled
  # No scripts.
  -Dlua=disabled -Djavascript=disabled
)
