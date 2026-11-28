# png-square-to-squircle

Crop a square PNG into a **squircle** (a superellipse). The edge is anti-aliased using each pixel's actual coverage. Pick Apple's icon shape with `a`, or choose any even exponent.

![Examples for n = 2, 4, a (5), 8 and 50](docs/examples.png)

## Usage

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python squircle.py icon.png a                 # Apple icon standard (n = 5)
.venv/bin/python squircle.py icon.png 4                 # classic squircle
.venv/bin/python squircle.py icon.png 8 -o rounded.png  # custom output path
.venv/bin/python squircle.py icon.png                   # asks for the shape
```

| Argument | Meaning |
|---|---|
| `input` | Square input image. Any format Pillow reads works; PNG is expected. |
| `shape` | `a` for the Apple standard, or an even integer ≥ 2. If omitted, the script asks for one. |
| `-o`, `--output` | Output path. The default is `<input>_squircle_<n>.png`, or `<input>_squircle_apple.png` for `a`. |
| `--supersample` | Number of sub-samples per axis for edge pixels (default `16`). |

The output is always an RGBA PNG. Pixels outside the shape become fully transparent. Any transparency already in the input is kept, because the new alpha is multiplied into the existing alpha.

You can also call it from Python:

```python
from PIL import Image
from squircle import crop_to_squircle

crop_to_squircle(Image.open("icon.png"), n=5).save("icon_squircle.png")
```

## The math

### The superellipse

A squircle is a special case of the **superellipse**, or Lamé curve. With the coordinates scaled so that the image covers the square $[-1, 1]^2$, it is the set of points

$$
|x|^n + |y|^n \le 1 .
$$

The exponent $n$ controls the shape:

| $n$ | Shape |
|---|---|
| 2 | a circle, $x^2 + y^2 \le 1$ |
| 4 | the classic "squircle" |
| 5 | the usual approximation of Apple's app-icon outline (`a`) |
| $\to \infty$ | the full square, since $\max(\lvert x\rvert, \lvert y\rvert) \le 1$ |

Unlike a rounded rectangle, which is straight lines joined by circular arcs, a superellipse has no point where the curvature jumps. The sides flow smoothly into the corners. That smoothness is why the shape looks "softer" than a rounded square of a similar size.

The script accepts only **even** integers so that $x^n$ is already non-negative and symmetric. With absolute values any real $n \ge 1$ would also work mathematically. `a` is the one deliberate exception and maps to $n = 5$. Apple's actual mask is a slightly different curve, a rounded rectangle whose curvature changes smoothly, but $n = 5$ is the standard superellipse approximation of it.

### Mapping pixels to the plane

For an $N \times N$ image, pixel column $i$ covers the interval $[i, i+1]$ in pixel space. The script maps that interval linearly onto $[-1, 1]$:

$$
x = \frac{2u}{N} - 1, \qquad u \in [0, N],
$$

so one pixel is $s = 2/N$ wide in the normalized coordinates, and the center of pixel $i$ is at $x_i = (i + \tfrac12)s - 1$. The same mapping applies to rows and $y$. As a result, the curve touches the middle of all four image edges.

### Anti-aliasing by area coverage

A hard inside/outside test would give jagged edges. Instead, each pixel's alpha is scaled by the **fraction of that pixel's area that lies inside the curve**:

$$
\alpha_{\text{out}} = \alpha_{\text{in}} \cdot \frac{\operatorname{area}(\text{pixel} \cap \text{squircle})}{\operatorname{area}(\text{pixel})} .
$$

The script estimates this fraction by supersampling. It splits the pixel into a $k \times k$ grid (default $k = 16$), tests the center of each sub-cell against $|x|^n + |y|^n \le 1$, and takes the share of sub-cells that pass. With $k = 16$ there are 256 samples, which is exactly the resolution of an 8-bit alpha channel.

### Only supersampling where it matters

Supersampling every pixel would waste work, because almost every pixel is clearly inside or clearly outside. The script uses a bound to skip those pixels safely. Define

$$
r(x, y) = \left(|x|^n + |y|^n\right)^{1/n},
$$

which is the $L^n$ norm of the point $(x, y)$. The curve is the level set $r = 1$. Every norm obeys the reverse triangle inequality, and for $n \ge 2$ the $L^n$ norm is never larger than the Euclidean norm. Together these give

$$
|r(p) - r(q)| \le \lVert p - q \rVert_n \le \lVert p - q \rVert_2 .
$$

So across a single pixel, $r$ can change by at most the distance from the pixel's center to its corner, the half-diagonal $h = s\sqrt{2}/2$. That means:

- If $r(\text{center}) < 1 - h$, the whole pixel is inside, so its coverage is 1.
- If $r(\text{center}) > 1 + h$, the whole pixel is outside, so its coverage is 0.
- Otherwise, the pixel is supersampled.

Only a thin band of pixels along the curve is supersampled, about $O(N)$ pixels out of $N^2$. The result is identical to supersampling the whole image, which the tests confirm (maximum difference 0).

### Checking the result

The area of the superellipse $|x|^n + |y|^n \le 1$ has a closed form:

$$
A(n) = \frac{4\,\Gamma\!\left(1 + \tfrac1n\right)^2}{\Gamma\!\left(1 + \tfrac2n\right)} .
$$

Dividing by the area of the square, 4, gives the fraction of the image that the shape should cover. Summing the coverage of every pixel in a 1000 × 1000 image reproduces this value to about 5 decimal places:

| $n$ | Sum of pixel coverage | Exact $A(n)/4$ |
|---|---|---|
| 2 | 0.785399 | 0.785398 ($\pi/4$) |
| 4 | 0.927039 | 0.927037 |
| 5 | 0.950153 | 0.950150 |
| 8 | 0.978464 | 0.978461 |
