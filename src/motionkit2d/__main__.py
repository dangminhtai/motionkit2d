"""Command line interface for MotionKit 2D."""
import argparse
import json
from pathlib import Path
import runpy
import sys

from . import Video, render, render_alpha, save_png_sequence, save_frame, storyboard, verify, frame_strip, catalog, gpu_info


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path,nargs='?',help='Python VIDEO project or schema_version=1 JSON manifest')
    parser.add_argument('--catalog',action='store_true',help='List bundled assets as JSON')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--audio',type=Path,help='Optional soundtrack source')
    parser.add_argument('--expect-audio',action='store_true',help='Require an audio stream when verifying')
    parser.add_argument('--crf',type=int,default=18)
    parser.add_argument('--backend',choices=('auto','cpu','gpu'),default='auto')
    parser.add_argument('--encoder',choices=('auto','cpu','nvenc','qsv','amf'),default='auto')
    parser.add_argument('--speed',choices=('fast','balanced','quality'),default='balanced')
    parser.add_argument('--workers',default='auto',help='Legacy CPU frame workers: auto or a positive integer')
    parser.add_argument('--devices',action='store_true',help='Probe GPU rendering and real hardware encoding')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--frame',type=int)
    mode.add_argument('--storyboard',action='store_true')
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--validate',action='store_true',help='Preflight graph properties at every frame and check audio sources')
    mode.add_argument('--quality',action='store_true',help='QC rendered source frames; exit 1 FAIL, 2 INCOMPLETE')
    parser.add_argument('--qc-video',type=Path,help='Decode this MP4 for --quality instead of rendering source frames')
    mode.add_argument('--strip',help='Consecutive frame interval START:STOP (exclusive)')
    mode.add_argument('--png-sequence',action='store_true',help='Write all frames as PNG files in a new directory')
    mode.add_argument('--alpha-webm',action='store_true',help='Encode RGBA frames as VP9 WebM')
    mode.add_argument('--preview',action='store_true',help='Serve a loopback browser preview with project reload')
    args=parser.parse_args()
    if args.devices:
        from .export import _binary
        from .acceleration import probe_encoder, ENCODERS
        ffmpeg=_binary('ffmpeg')
        print(json.dumps({'gpu':gpu_info(),'encoders':[
            probe_encoder(ffmpeg,c,1024,576,30,args.speed) for c in ENCODERS.values()]},indent=2))
        return
    if args.catalog:
        print(json.dumps(catalog.describe(),ensure_ascii=False,indent=2))
        return
    if args.project is None:
        parser.error('project is required unless --catalog is used')

    if args.expect_audio and not args.verify:
        parser.error('--expect-audio is only used with --verify')
    if args.qc_video and not args.quality: parser.error('--qc-video requires --quality')
    if args.audio and any((args.frame is not None,args.storyboard,args.verify,args.strip,args.png_sequence,args.alpha_webm)):
        parser.error('--audio is only used when rendering MP4')
    project_path=args.project.resolve()
    if args.preview:
        from .preview import serve_preview
        serve_preview(project_path,backend='cpu' if args.backend=='auto' else args.backend)
        return
    if project_path.suffix.lower()=='.json':
        from .compiler import load_manifest, ManifestError
        try: video=load_manifest(project_path)
        except ManifestError as error: parser.error(str(error))
    else:
        sys.path.insert(0,str(project_path.parent))
        try:
            project=runpy.run_path(str(project_path))
        finally:
            sys.path.pop(0)
        video=project.get('VIDEO')
    if not isinstance(video,Video):
        parser.error('The project must expose VIDEO = Video(...)')
    base=Path('output')/args.project.stem
    if args.quality:
        from .qc import quality_report
        result=quality_report(video,decoded_path=args.qc_video)
        if args.output:
            from .manifest import save_manifest
            save_manifest(result,args.output)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        raise SystemExit({'PASS':0,'FAIL':1,'INCOMPLETE':2}[result['status']])
    if args.validate:
        from .manifest import preflight
        try: result=preflight(video)
        except (ValueError,TypeError,KeyError,OSError) as error: parser.error(str(error))
        print(json.dumps(result,indent=2))
        return
    if args.frame is not None:
        result=save_frame(video,args.frame,args.output or base.with_name(f'{base.name}_{args.frame:04d}.png'),backend=args.backend)
    elif args.storyboard:
        result=storyboard(video,args.output or base.with_name(f'{base.name}_storyboard.png'),backend=args.backend)
    elif args.verify:
        result=verify(video,args.output or base.with_suffix('.mp4'),audio=args.expect_audio or bool(video.audio))
        print(json.dumps(result,indent=2))
        return
    elif args.strip:
        try:
            start,stop=map(int,args.strip.split(':'))
            if not 0<=start<stop<=video.frame_count:
                raise ValueError
        except ValueError:
            parser.error('--strip requires 0 <= START < STOP <= frame_count')
        result=frame_strip(video,range(start,stop),args.output or base.with_name(f'{base.name}_strip.png'),backend=args.backend)
    elif args.png_sequence:
        result=save_png_sequence(video,args.output or base.with_name(f'{base.name}_frames'))
    elif args.alpha_webm:
        result=render_alpha(video,args.output or base.with_suffix('.webm'))
    else:
        try:
            workers='auto' if args.workers=='auto' else int(args.workers)
            if workers!='auto' and workers<1: raise ValueError
        except ValueError:
            parser.error('--workers requires auto or a positive integer')
        def progress(index,total):
            if index%90==0 or index==total:
                print(f'{index}/{total} frames',flush=True)
        report={}
        result=render(video,args.output or base.with_suffix('.mp4'),
                      audio=args.audio,crf=args.crf,progress=progress,
                      backend=args.backend,encoder=args.encoder,speed=args.speed,
                      workers=workers,project_path=project_path,report=report)
        print(json.dumps(report,indent=2))
    print(result)


if __name__=='__main__':
    main()
