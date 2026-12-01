# PIDgeon

<img src="software/desktop/pidgeon/gui/assets/pidgeon.svg" width="96" align="right" alt="PIDgeon: a pigeon flying along a ramp">

PIDgeon is made of software only: a simulated drone whose height is controlled by a PID, to show in class what each term does and to let students try the tuning themselves. There is nothing to build.

It is one of the [SysteMINI](https://github.com/AleGiuseppi/SysteMINI), the small control systems of the course «Automazione» at Sapienza University of Rome.

| What | Where |
|---|---|
| The program for the lecturer's PC: twelve guided lessons on P, PI and PID, on a drone and on an oven. | [`software/desktop/`](software/desktop/) |
| The tuning challenge for the students: a web page with three sliders, two challenges and a mark. | [alegiuseppi.github.io/pidgeon-web](https://alegiuseppi.github.io/pidgeon-web/) |

![The window of PIDgeon during the lesson on the derivative term](software/desktop/pidgeon.png)

**Status.** The software works (in Italian atm) but the lectures still use auto-summary text of my personal drafts instead of proper comments. Minor issues related to unclear labels and slow downs due to the real-time computation of filters in noisy scenarios.

## Licence

© 2026 Alessandro Giuseppi. Everything in this repository is released under the [Creative Commons Attribution-NonCommercial 4.0 International](LICENSE) licence (CC BY-NC 4.0).

- **Allowed:** using, changing and sharing it for research, teaching and personal use, giving credit: «PIDgeon, Alessandro Giuseppi, Sapienza University of Rome», with a link to this repository.
- **Not allowed:** commercial use. For that, contact the author.

## Acknowledgements

This work was partially funded and supported by [Automation Intelligence and Control](https://www.ai-co.eu) (AI-CO), a startup of Sapienza University of Rome.
