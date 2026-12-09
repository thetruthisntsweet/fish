"""SS1: is the game the right unit to resample? (Maths Stretch Goals, SS1 Simulation Plan.)

The study's intervals are game-level bootstraps (Research Questions §5.4), which treat games as
independent although the same people play many games. This package simulates corpora in which
players have lasting traits and measures how often each interval method covers the truth.

- ``settings``: one setting of the grid, and the fixed shape of a simulated game.
- ``corpus``: a simulated corpus, its test sets, and the shares each observation carries.
- ``truth``: what each test set's interval should cover.
"""
