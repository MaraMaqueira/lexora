"""Desktop entry point. No network or elevated privileges are required."""
import argparse
from pathlib import Path
from lexora.ui import App
from lexora.platforms import data_dir
from lexora.instance import InstanceLock, AlreadyRunning
from lexora.activation import request_search, consume_search


def main():
    parser = argparse.ArgumentParser(description='Lexora desktop text expander')
    parser.add_argument('--portable', action='store_true')
    parser.add_argument('--background', action='store_true')
    parser.add_argument('--search', action='store_true', help='Open search in the running library or start Lexora')
    parser.add_argument('--data-dir', type=Path)
    args = parser.parse_args()
    directory = (args.data_dir or data_dir(args.portable)).resolve()
    try:
        with InstanceLock(directory):
            consume_search(directory)
            app = App(directory, args.portable, args.background)
            if args.search:
                app.root.after(100, app.search_dialog)
            app.run()
    except AlreadyRunning:
        if args.search:
            request_search(directory)
        elif not args.background:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk(); root.withdraw()
            messagebox.showinfo('Lexora', 'Lexora ya está abierto / Lexora is already running.')
            root.destroy()


if __name__ == '__main__':
    main()
