# Evolve

A genetic algorithm made in Unity that evolves houses to resist the wind.

## Structure

| Folder | Assembly | Content |
|---|---|---|
| `Assets/Logic` | `Evolve` | Genome, genetic algorithm, house builder, wind model, fitness. No scene code. |
| `Assets/Unity` | `Evolve.Unity` | Island, run browser, simulation without the island, house view. |
| `Assets/Tests` | `Evolve.Tests` | Edit mode tests of the logic. |

Scenes: `Simulation` (evolution without the island) and `Browser` (shows the recorded runs, in `Assets/Runs`).

## Building houses

Each gene is one voxel of a 16 × 16 × 16 grid: wood or air. To build the house:

1. Keep only the largest connected part.
2. Move it down until its lowest voxel is on the ground.
3. Fill the air that the outside air cannot reach. The ground closes the bottom.
4. Make the inside hollow, so that only the walls are left.
5. Make the surface mesh with Surface Nets, then smooth it (`smoothingIterations`). Each vertex moves to the mean of its neighbors, stays in its cell, and the vertices of the floor stay on the ground.

## Genetic algorithm

1. Start with N smooth random shapes. Each shape is the sum of a few random blobs, with a random volume.
    Each shape has a closed interior of at least the minimum volume.
2. Give each house a score: the lowest wind speed that makes it fail.
    The score gets lower if the closed interior of the house is smaller than the minimum, or if its builder does not have enough wood.
    A hole in a wall opens the room, thus the room does not count as interior.
3. Breed the next generation. The 10 best houses stay as they are. Then make the other children. For each child:
    - Pick 3 random houses. The best of the 3 is parent A. Do the same for parent B.
    - Each gene comes from parent A or parent B, at random.
    - Each gene flips with a probability of 1 / genome length.
4. Repeat.

## Island

The `IslandSimulation` component runs the evolution in a scene. Each generation lives for one year on the island:

- Each inhabitant cuts trees until it has the wood for the walls of its house. Then it harvests apples. A tree has apples again 10 days after a harvest.
- At the end of the year, each inhabitant builds its house where it stands. The lowest part of the house touches the ground.
- Wood: with less wood than the wall volume, the house is weaker.
- Apples: more apples make the house stronger, up to a limit.
- Altitude: the wind is stronger high on the island.

Without the island, `SimulationRunner` runs the evolution on a worker thread. Each house then gets the material budget as wood.

## Simulation

A simplified wind model is used. Each triangle of the house gets a wind force, and the model adds all of them. A raycast tells if another part of the house hides a triangle from the wind.

With the mass of the house, the wind speed at which the house slides, lifts off or tips over is computed directly without testing stronger and stronger winds.

Note that this is not realistic, as the house is 100% rigid and cannot break whatsoever.
