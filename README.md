# Evolve

A genetic algorithm made in Unity that evolves houses to resist the wind.

## Building houses

Each gene is one cell of an 8 × 8 × 8 grid. Two genomes can mix in a sensible way, because the same gene always controls the same area of the house. The house is a smoothed version of that grid. It is then snapped to the ground, floating parts are removed, and the inside is made hollow.

## Genetic algorithm

1. Starts with N random houses.
2. Give each house a score: the lowest wind speed that makes it fail. 
    The score is 0 if a person cannot live inside, or if the walls use too much material.
3. Breed the next generation. The 2 best houses stay as they are. Then make 98 children. For each child:
    - Pick 3 random houses. The best of the 3 is parent A. Do the same for parent B.
    - Mix the genomes of the two parents.
    - Change a few genes by a small random amount.
4. Repeat M times.

## Simulation

A simplified wind model is used. Each triangle of the house gets a wind force, and the model adds all of them. A raycast tells if another part of the house hides a triangle from the wind.

With the mass of the house, the wind speed at which the house slides, lifts off or tips over is computed directly without testing stronger and stronger winds.

Note that this is not realistic, as the house is 100% rigid and cannot break whatsoever.
