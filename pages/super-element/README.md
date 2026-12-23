# Teaching a 1978 computer how a tall wall sways in an earthquake

A short reading page about a 1978 engineering PhD thesis on precast concrete panel shear walls
in earthquakes, a wall you can take panels out of, and its "super element", a shortcut that cut the computer time. It also says
where the work to digitize the thesis stands.

Live at <https://explainers.kphutt.com/super-element/>.

## Files

- `index.html`: the text, and one inline SVG drawing and the table of numbers the wall uses.
- `wall.js`: the wall you can take a panel out of. It reads every number it shows from that table.
  Without the script the page still has the text and the table.
- `style.css`: the stylesheet, which also loads the self-hosted fonts.
- Fonts: Inter and Space Grotesk, under the SIL Open Font License, from the shared `pages/assets/fonts/`.

## Content

The text summarizes the thesis in plain words and was checked against it. The page carries no
scans, page images, figures or long excerpts from the thesis. The table repeats 14 numbers from
Table 5.6 (page 181), and `scripts/test_super_element.py` checks them. How far the walls lean and
how long a sway takes come from those numbers; the sway is drawn 25 times larger than life, and
the shape of the lean and the way the shaking fades are a sketch. The drawing of one panel, split
into small pieces and as one super element, and the landing card's preview
(`pages/assets/previews/super-element.svg`, animated, and `super-element-still.svg` for visitors who prefer reduced motion) were made for this site.

## Source

Hans-Peter Huttelmaier, *Dynamic Analysis of Shear Walls and Discretely Connected Panel Structures Using a Super Finite Element Technique*, PhD thesis, Concordia University, 1978. Available from Concordia’s Spectrum repository: <https://spectrum.library.concordia.ca/id/eprint/3069/>
