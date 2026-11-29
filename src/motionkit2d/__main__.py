"""Command line interface for MotionKit 2D."""
import argparse
import json
from pathlib import Path
import runpy
import sys

from . import Video, render, save_frame, storyboard, verify


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path,help='Python file defining VIDEO = Video(...)')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--audio',type=Path,help='Optional soundtrack source')
    parser.add_argument('--expect-audio',action='store_true',help='Require an audio stream when verifying')
    parser.add_argument('--crf',type=int,default=18)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--frame',type=int)
    mode.add_argument('--storyboard',action='store_true')
    mode.add_argument('--verify',action='store_true')
    args=parser.parse_args()

    if args.expect_audio and not args.verify:
        parser.error('--expect-audio is only used with --verify')
    if args.audio and any((args.frame is not None,args.storyboard,args.verify)):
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
        result=verify(video,args.output or base.with_suffix('.mp4'),audio=args.expect_audio)
        print(json.dumps(result,indent=2))
        return
    else:
        def progress(index,total):
            if index%90==0 or index==total:
                print(f'{index}/{total} frames',flush=True)
        result=render(video,args.output or base.with_suffix('.mp4'),
                      audio=args.audio,crf=args.crf,progress=progress)
    print(result)


if __name__=='__main__':
    main()
