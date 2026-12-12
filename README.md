# Desktop Cat

Turn photos of your own cat into a pixel-art pet that lives on your Windows taskbar.

![A pixel cat walking, jumping, being petted and falling asleep on a taskbar](docs/demo.gif)

It walks, runs, jumps, naps and sticks its tongue out on its own, and it reacts to your mouse.

## Make your cat

You need Windows 10 or 11, [Python 3.10 or newer](https://www.python.org/downloads/), and an AI image maker that accepts photos, such as ChatGPT or Gemini.

1. Click **Code > Download ZIP** at the top of this page and unzip it.
2. Double-click **Make My Cat.bat**. The first run takes a minute or two.
3. Click **Copy instructions**. In the image maker, attach 4 or 5 clear photos of your cat, paste the instructions and send.
4. Save the picture it makes. Back in the window, click **Choose picture**, check the preview, then click **Start my cat**.

After that, **Start Cat.bat** brings your cat back any time. No photos yet? Click **Use the built-in cat**.

<img src="docs/setup.png" width="420" alt="The setup window, showing three steps and a preview of the 20 poses">

## Play

| While pointing at the cat | What happens |
|---|---|
| Click | Gets petted |
| Drag | Gets picked up, and dropped or tossed when you let go |
| Double-click, or the mouse's forward button | Jumps |
| Back button | Zoomies |
| Press the scroll wheel | Tongue out |
| Scroll | Gets stroked, with hearts |
| Right-click | Naps above the clock until you wake it |

**On/off:** press `Ctrl+Alt+C`, or click the cat icon by the clock. If the icon is hidden, look behind the **^** arrow.

**Right-click the icon** for size, follow my mouse, start with Windows, and quit.

## If something looks wrong

- **"The background isn't one flat colour":** ask the image maker for the same sheet on a solid magenta `#FF00FF` background.
- **Cats cut off or merged:** ask for more empty space between poses, and exactly 4 columns by 5 rows.
- **The cat walks backwards:** ask for rows 1 and 2 to face right.
- **Windows warns about the .bat file:** that happens with files downloaded from the internet. You can open it in Notepad to read it first.

Image makers vary, so it may take a couple of tries to get a good sheet. The importer is tested on sheets generated from the built-in cat, with noise, JPEG damage, uneven spacing and different coat colours.

## Privacy

This app never uploads your photos. You give them to the image maker yourself, so its privacy policy applies. The app goes online only for the first setup, when it downloads its Python packages.

## How it works

| File | Job |
|---|---|
| `setup_cat.pyw` | The setup window |
| `prompt.txt` | The instructions for the image maker |
| `import_cat.py` | Removes the background and cuts the sheet into 20 frames |
| `pet.pyw` | The cat: movement, animation and mouse |
| `tray.py` | The icon by the clock and the keyboard shortcut |
| `make_default_cat.py` | Draws the built-in cat in code |

Run the tests with `python -m unittest discover tests`.

To remove the cat, turn off **Start with Windows** in its menu, quit, and delete the folder.

Inspired by an Instagram reel by the_ecomjet, who did this on a Mac.

## Licence

[MIT](LICENSE)
