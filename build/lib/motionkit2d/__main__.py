"""Command line interface for MotionKit 2D."""
import argparse
import json
from pathlib import Path
import runpy
import sys

from . import Video, render, save_frame, storyboard, verify, frame_strip, catalog


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path,nargs='?',help='Python file defining VIDEO = Video(...)')
    parser.add_argument('--catalog',action='store_true',help='List bundled assets as JSON')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--audio',type=Path,help='Optional soundtrack source')
    parser.add_argument('--expect-audio',action='store_true',help='Require an audio stream when verifying')
    parser.add_argument('--crf',type=int,default=18)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--frame',type=int)
    mode.add_argument('--storyboard',action='store_true')
    mode.add_argument('--verify',action='store_true')
    mode.add_argument('--strip',help='Consecutive frame interval START:STOP (exclusive)')
    args=parser.parse_args()
    if args.catalog:
        print(json.dumps(catalog.describe(),ensure_ascii=False,indent=2))
        return
    if args.project is None:
        parser.error('project is required unless --catalog is used')

    if args.expect_audio and not args.verify:
        parser.error('--expect-audio is only used with --verify')
    if args.audio and any((args.frame is not None,args.storyboard,args.verify,args.strip)):
        parser.error('--audio is only used when rendering MP4')
    project_path=args.project.resolve()
    sys.path.insert(0,str(project_path.parent))
    try:
        project=runpy.run_path(str(project_path))
    finally:
        sys.path.pop(0)
    video=project.get('VIDEO')
    if not isinstance(video,Video):
        parser.error('The project must expose VIDEO = Video(...)')
    base=Path('output')/args.project.stem
    if args.frame is not None:
        result=save_frame(video,args.frame,args.output or base.with_name(f'{base.name}_{args.frame:04d}.png'))
    elif args.storyboard:
        result=storyboard(video,args.output or base.with_name(f'{base.name}_storyboard.png'))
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
        result=frame_strip(video,range(start,stop),args.output or base.with_name(f'{base.name}_strip.png'))
    else:
        def progress(index,total):
            if index%90==0 or index==total:
                print(f'{index}/{total} frames',flush=True)
        result=render(video,args.output or base.with_suffix('.mp4'),
                      audio=args.audio,crf=args.crf,progress=progress)
    print(result)


if __name__=='__main__':
    main()
