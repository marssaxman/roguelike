#!/usr/bin/env python3

import argparse
from pathlib import Path
import sys

import numpy as np
from numpy.typing import NDArray

# Allow direct execution from the repository root using the game's module names.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from generation_seeds import GenerationSeeds, Stream, choose_seed, parse_seed
from maze import create, render
from maze.basemap import BaseMap, Position
from maze.towermap import TowerMap


SPACE = 0x0020
PLUS_SIGN = 0x002B
FULL_STOP = 0x002E
BULLET_OPERATOR = 0x2219
MIDDLE_DOT = 0x00B7
BOX_DRAWINGS_LIGHT_TRIPLE_DASH_VERTICAL = 0x2506
BOX_DRAWINGS_LIGHT_QUADRUPLE_DASH_HORIZONTAL = 0x2508
BOX_DRAWINGS_DOUBLE_HORIZONTAL = 0x2550
BOX_DRAWINGS_DOUBLE_VERTICAL = 0x2551
BOX_DRAWINGS_DOUBLE_DOWN_RIGHT = 0x2554
BOX_DRAWINGS_DOUBLE_DOWN_LEFT = 0x2557
BOX_DRAWINGS_DOUBLE_UP_RIGHT = 0x255A
BOX_DRAWINGS_DOUBLE_UP_LEFT = 0x255D
BOX_DRAWINGS_VERTICAL_SINGLE_RIGHT_DOUBLE = 0x255E
BOX_DRAWINGS_DOUBLE_VERTICAL_RIGHT = 0x2560
BOX_DRAWINGS_VERTICAL_SINGLE_LEFT_DOUBLE = 0x2561
BOX_DRAWINGS_DOUBLE_VERTICAL_LEFT = 0x2563
BOX_DRAWINGS_DOUBLE_DOWN_HORIZONTAL = 0x2566
BOX_DRAWINGS_DOWN_DOUBLE_HORIZONTAL_SINGLE = 0x2565
BOX_DRAWINGS_UP_DOUBLE_HORIZONTAL_SINGLE = 0x2568
BOX_DRAWINGS_DOUBLE_UP_HORIZONTAL = 0x2569
BOX_DRAWINGS_DOUBLE_VERTICAL_HORIZONTAL = 0x256C
BOX_DRAWINGS_LIGHT_DIAGONAL_CROSS = 0x2573
WHITE_SQUARE_WITH_ROUNDED_CORNERS = 0x25A2
WHITE_SQUARE_CONTAINING_BLACK_SMALL_SQUARE = 0x25A3
GEAR = 0x2699
BLACK_LARGE_SQUARE = 0x2B1B

def to_chars(maze: BaseMap, exterior_door: Position | None = None) -> NDArray[np.uint32]:
    grid = np.full(shape=maze.shape, dtype=np.uint32, fill_value=SPACE)
    palette = render.Palette(
        void=SPACE,
        floor=FULL_STOP,
        door=PLUS_SIGN,
        door_H=BOX_DRAWINGS_LIGHT_QUADRUPLE_DASH_HORIZONTAL,
        door_V=BOX_DRAWINGS_LIGHT_TRIPLE_DASH_VERTICAL,
        wall=WHITE_SQUARE_CONTAINING_BLACK_SMALL_SQUARE,
        wall_B=BOX_DRAWINGS_DOWN_DOUBLE_HORIZONTAL_SINGLE,
        wall_R=BOX_DRAWINGS_VERTICAL_SINGLE_RIGHT_DOUBLE,
        wall_RB=BOX_DRAWINGS_DOUBLE_DOWN_RIGHT,
        wall_A=BOX_DRAWINGS_UP_DOUBLE_HORIZONTAL_SINGLE,
        wall_AB=BOX_DRAWINGS_DOUBLE_VERTICAL,
        wall_AR=BOX_DRAWINGS_DOUBLE_UP_RIGHT,
        wall_ARB=BOX_DRAWINGS_DOUBLE_VERTICAL_RIGHT,
        wall_L=BOX_DRAWINGS_VERTICAL_SINGLE_LEFT_DOUBLE,
        wall_LB=BOX_DRAWINGS_DOUBLE_DOWN_LEFT,
        wall_LR=BOX_DRAWINGS_DOUBLE_HORIZONTAL,
        wall_LRB=BOX_DRAWINGS_DOUBLE_DOWN_HORIZONTAL,
        wall_LA=BOX_DRAWINGS_DOUBLE_UP_LEFT,
        wall_LAB=BOX_DRAWINGS_DOUBLE_VERTICAL_LEFT,
        wall_LAR=BOX_DRAWINGS_DOUBLE_UP_HORIZONTAL,
        wall_LARB=BOX_DRAWINGS_DOUBLE_VERTICAL_HORIZONTAL,
        debug=GEAR,
    )
    render.tiles(maze.tiles, grid, palette)
    if maze.entry:
        x,y = maze.entry
        grid[x,y] = ord(">")
    if maze.exit:
        x,y = maze.exit
        grid[x,y] = ord("<")
    if exterior_door is not None:
        grid[exterior_door] = BOX_DRAWINGS_LIGHT_DIAGONAL_CROSS
    return grid


def print_maze(maze: BaseMap, exterior_door: Position | None = None) -> None:
    text = to_chars(maze, exterior_door)
    for y in range(maze.shape[1]):
        line = ""
        for x in range(maze.shape[0]):
            line += chr(text[x, y])
        print(line)


def print_tower(tower: TowerMap) -> None:
    for level, maze in enumerate(tower.levels):
        print_maze(maze, tower.exterior_door if level == 0 else None)
        line = ""
        for x in range(maze.shape[0]):
            line += "-"
        print(line)


if __name__ == '__main__':
    argparser = argparse.ArgumentParser()
    argparser.add_argument(
        "-s",
        "--seed",
        help="reuse a 32-bit tower seed",
        type=parse_seed,
    )
    argparser.add_argument(
        "-x",
        "--width",
        help="game board horizontal dimension",
        type=int,
    )
    argparser.add_argument(
        "-y",
        "--height",
        help="game board vertical dimension",
        type=int,
    )
    argparser.add_argument(
        "--box_size",
        help="base grid cell size",
        type=int,
    )
    argparser.add_argument(
        "--stories",
        help="number of levels for three-dimensional maze",
        type=int,
    )
    args = argparser.parse_args()

    seeds = GenerationSeeds(choose_seed(args.seed))
    rng = seeds.rng(Stream.GEOMETRY)

    width: int = args.width or 80
    height: int = args.height or 50
    box_size: int = args.box_size or max(4, (width + height) // 16)
    stories: int | None = args.stories

    print(seeds.label())
    print(f"x,y=({width},{height}) box_size={box_size} stories={stories or 1}")
    if stories:
        tower = create.tower(
            shape=(width, height),
            box_size=box_size,
            stories=stories,
            rng=rng
        )
        print_tower(tower)
    else:
        maze = create.level(
            shape=(width, height),
            box_size=box_size,
            rng=rng
        )
        print_maze(maze)

