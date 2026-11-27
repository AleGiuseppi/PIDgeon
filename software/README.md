# PIDgeon: software

| What | Where | Runs on |
|---|---|---|
| The classroom demonstrator: a drone and an oven under PID control, live or in repeatable runs, with guided lessons. | [`desktop/`](desktop/) | PC, with Python |
| The tuning challenge for the students. | [alegiuseppi.github.io/pidgeon-web](https://alegiuseppi.github.io/pidgeon-web/) | Any browser, a phone too |

**Where to start.**
- **To teach:** the desktop program. It sets up each lesson by itself and says what to look at.
- **To let the students play:** the web page. Nothing to install.

## The tuning challenge

A drone must fly where it is told, and there are three sliders: Kp, Ki and Kd.

- **Challenge 1.** Take the drone to 10 m, keep it there when a load is hooked on at 10 s, then at 20 s come down to 3 m without touching the ground.
- **Challenge 2.** Take off to 8 m and follow three sines: a normal one, a smaller one, a faster one. It is unlocked by the first challenge.

Each trial gets a mark from 0 to 100; touching the ground after take-off gives 0. Two other birds fly the same trial beside the drone:

- **The pigeon** uses the same PID as the student, with a tuning found by optimisation. In the first challenge the mark is 100 when the student does as well as the pigeon.
- **The hummingbird** also has feed-forward and anti-windup. It shows what a PID alone cannot do.

The page uses the same model of the drone as the desktop program. Its code is not in this repository.
