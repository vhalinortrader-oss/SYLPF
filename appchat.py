"""Atalho para abrir o chat. A interface fica em app.py."""

import tkinter as tk

from app import AppChat


def main():
    janela = tk.Tk()
    AppChat(janela)
    janela.mainloop()


if __name__ == "__main__":
    main()
