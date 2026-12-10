import argparse
from pathlib import Path
from lexora.ui import App
from lexora.platforms import data_dir

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description='Lexora desktop text expander')
    parser.add_argument('--portable',action='store_true')
    parser.add_argument('--background',action='store_true')
    parser.add_argument('--data-dir',type=Path)
    args=parser.parse_args()
    App(args.data_dir or data_dir(args.portable),args.portable,args.background).run()
