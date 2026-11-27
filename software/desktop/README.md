# PIDgeon: desktop program

A window that shows P, PI, PD and PID control on two simulated systems: a **drone**, whose height is controlled, and an **oven**, whose temperature is controlled. The interface is in Italian.

![The window during the lesson on the derivative term](pidgeon.png)

## Starting it

On Windows, double-click `run.bat`. Or, from this folder:

    python -m pip install -r requirements.txt
    python -m pidgeon

It needs Python 3 with PySide6, pyqtgraph and numpy.

## The two systems

- **Drone.** An integrating process with viscous friction: thrust from 0 to 20 N, and gravity to compensate. Disturbances: a gust, and a load hooked on.
- **Oven.** A self-regulating process with delay: power from 0 to 100 W. Disturbances: a cold piece put in, and the door left open. It is about ten times faster than a real oven, to fit in a lesson. It is there for identification and for the Ziegler-Nichols methods, which make no sense on the drone.

Changing the system changes by itself the ranges of the sliders, the names of the disturbances and the animation.

## Two ways of using it

- **Live.** The system runs all the time and the gains are changed on the fly.
- **Experiment.** Runs of a fixed length, which can be repeated and compared.

## Guided lessons

Choose a lesson from the list above the drone. The program sets the system, the controller, the reference and the events, starts the run and shows a short text on what to look at. **Avanti** goes to the next step, **Riapplica** restores the step after the sliders have been touched.

The twelve lessons:

1. P only, and manual reset
2. PI
3. PID, with a growing Kd
4. Derivative kick
5. Windup and anti-windup
6. Noise, and the filter on the derivative
7. Disturbances: gust and load
8. Tuning up to instability
9. Tracking a ramp and a sine
10. Feed-forward: gravity, measured load, inversion of the model, model error
11. Oven: identification from the reaction curve, and Ziegler-Nichols in open loop
12. Oven: Ziegler-Nichols in closed loop (critical gain and period), and Tyreus-Luyben

The lessons on the oven draw the construction of the method on the plot: the tangent with its three parameters, or the peaks of the oscillation with its period.

## Comparing two tunings

**Congela fantasma** sets the current run aside. It stays in the plots as a dashed trace and, in the experiment mode, as the outline of a second drone that flies the frozen run again beside the live one. There are at most two of them: with the output and the reference, they are the only colours that stay apart on a projector and for colour-blind people.

The table under the plots gives, for each run: overshoot, rise time, settling time, steady-state error, period of oscillation and tracking error.

## The code

| Path | What it is |
|---|---|
| `pidgeon/core/` | The simulation, without the window: systems, controllers, references, disturbances, metrics. |
| `pidgeon/gui/` | The window: panels, animation, plots. |
| `pidgeon/scenarios/lessons.py` | The lessons, as data: to add one, copy a block. |

A new system is a class in `pidgeon/core/plants/` and its animation in `pidgeon/gui/animations/`; a new controller is a class in `pidgeon/core/controllers/`. Sliders and plots build themselves from what the class declares.
