# Introduction to Spatial Optimisation
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/ljwolf/intro-to-spatialopt/HEAD?urlpath=lab/)

*Levi John Wolf*

University of Bristol 

levi.john.wolf@bristol.ac.uk

## Setup

### Step 1: Download the workshop material

If you are comfortable with GitHub and `git`, the command-line program, you can download the workshop materials by cloning my repository:

```sh
git clone https://github.com/ljwolf/intro-to-spatialopt
cd intro-to-spatialopt
```

If you are not comfortable with GitHub, download the repository to your computer as a zip file from the workshop website. To do this, go to <https://github.com/ljwolf/intro-to-spatialopt>, click on the green button labelled "< > Code <i class="fa-regular fa-angle-down"></i>", then click the "<i class="fa-regular fa-file-zipper"></i> Download Zip" option. 

### Step 2: Install the required Python packages

#### Option A: using `pixi` (recommended)

If you have [`pixi`](https://pixi.sh) installed, everything you need is described in `pixi.toml`. From inside the `intro-to-spatialopt` folder, run:

```bash
pixi install
```

That's it! You can skip to Step 3.

#### Option B: using `conda`

To follow along with the workshop material, it is best if you install Anaconda, a scientific python computing environment. If you do not yet have Anaconda installed, you can install miniconda
(<https://conda.io/miniconda.html>) or the (larger) Anaconda distribution (<https://www.anaconda.com/download/>). 

Using the `conda` program from your command line or within the anaconda prompt, we recommend using the following terminal commands to set up your environment: 

```bash
# we want to use only the community-distributed packages on "conda-forge" 
conda config --add channels conda-forge
conda config --set channel_priority strict
# and, we want to use the faster implementation of conda, called "mamba"
conda install mamba
# Then, we want to create our actual environment
mamba env create --file environment.yml
# and finally, activate the environment
conda activate spatialopt
```

If you are using the "Anaconda Navigator" interface, you can import the workshop environment using [the steps described in its documentation.](https://docs.anaconda.com/free/navigator/tutorials/manage-environments/#importing-an-environment)

If you would prefer not to install everything on your own computer, you can follow along with the materials online using Binder [![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/ljwolf/intro-to-spatialopt/HEAD?urlpath=lab/) to open the notebooks without having to install any software. 

### Step 3: starting Jupyter Lab

The workshop materials are written as [Quarto](https://quarto.org) documents (`.qmd` files), and we will work through them as Jupyter Notebooks in [Jupyter Lab](https://jupyterlab.readthedocs.io/en/stable/), the next-generation user interface for Project Jupyter. Jupyter Notebooks are a literate and interactive programming environment for scientific computing.

If you are using `pixi`, the following command will make the notebooks (`.ipynb` files) from the Quarto documents and start Jupyter Lab for you:

```bash
pixi run lab
```

If you are using `conda`, you first must activate the spatialopt environment, then make the notebooks, and then start Jupyter Lab:

```bash
conda activate spatialopt
quarto convert 00-knapsack.qmd
quarto convert 01-median.qmd
quarto convert 02-coverage.qmd
jupyter lab
```

Alternatively, you can open and run the `.qmd` files directly in an editor that supports Quarto, such as [VS Code](https://quarto.org/docs/tools/vscode/) or [Positron](https://positron.posit.co).

### Rendering the materials as web pages

To build the workshop materials (and answers) as HTML pages, run:

```bash
pixi run render   # or, in the conda environment, `quarto render`
```

### Workshop data

The later notebooks use a snapshot of open data (Census 2021 small areas, OpenStreetMap features, and the road network) for the area covered by the Bristol postcodes. The notebooks download this automatically the first time you need it, so you only need an internet connection once.

To rebuild the snapshot yourself (this takes about 15 minutes), run:

```bash
pixi run data
```

### Re-computing the driving distances

The `cost_table.csv` file contains the shortest driving distance (in metres) between every pair of Bristol postcodes over the OpenStreetMap road network. It is built by `02-compute-costs.py`, which needs an internet connection to download the road network. To rebuild it, run:

```bash
pixi run costs
```
### Acknowledgements

This material was generated with help, thanks, and perspective from [`spopt` contributors](https://github.com/pysal/spopt/graphs/contributors), funding from Google Summer of Code and the Association of Geographic Information Laboratories, Europe (AGILE). 
