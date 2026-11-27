"""Le lezioni guidate. Ogni passo: titolo, testo per il proiettore, azioni.

Per aggiungere una lezione basta un nuovo ``register(Scenario(...))`` in coda.
I valori numerici citati nei testi sono quelli del drone di default
(m = 1 kg, c = 0.5 N·s/m, Tmax = 20 N) e del forno di default
(K = 0.5 °C/W, τ = 8 s, τh = 2 s, L = 1 s, Pmax = 100 W).
"""
from pidgeon.scenarios.base import (Scenario, Step, clear_ghosts, controller, duration, events, freeze,
                                    mode, noise, overlay, param, plant, play, reference, register, speed)

# Stato di partenza comune: esperimento a velocità reale, drone e PID ai default, gradino 0 -> 10 m.
BASE = (
    plant("drone"),
    param("plant", "m", 1.0), param("plant", "c", 0.5), param("plant", "Tmax", 20.0),
    param("plant", "dm", 0.5), param("plant", "carico", False),
    noise(0.0),
    controller("pid"),
    param("controller", "tipo", "PID"),
    param("controller", "Kp", 4.0), param("controller", "Ki", 1.0), param("controller", "Kd", 2.0),
    param("controller", "Tf", 0.05), param("controller", "u0", 0.0),
    param("controller", "deriv_su", "errore"), param("controller", "anti_windup", "nessuno"),
    param("controller", "Tt", 0.5),
    reference("step"),
    param("reference", "t0", 1.0), param("reference", "y_ini", 0.0), param("reference", "y_fin", 10.0),
    mode("esperimento"), speed(1.0), duration(15.0), events(),
    clear_ghosts(),
)

register(Scenario(
    key="p_only", title="1. Solo P: errore a regime",
    summary="Il controllo proporzionale da solo non porta il drone al riferimento.",
    steps=(
        Step("Solo P", (
            "Con il solo termine proporzionale il drone si ferma sotto il riferimento. "
            "All'equilibrio la spinta deve bilanciare il peso: Kp·e = m·g, quindi e = m·g/Kp ≈ 2.5 m. "
            "Guarda la colonna «Err. regime» nella tabella."),
            BASE + (param("controller", "tipo", "P"), duration(30.0), play())),
        Step("Kp più alto", (
            "Raddoppiando Kp l'errore si dimezza (≈ 1.2 m) ma la risposta oscilla di più. "
            "Per quanto alto sia Kp, l'errore non si annulla mai: serve una spinta anche a errore zero."),
            (freeze(), param("controller", "Kp", 8.0), play())),
        Step("Reset manuale", (
            "Aggiungendo a mano un bias u₀ pari al peso (9.81 N) il P arriva al riferimento: "
            "è il «reset manuale» degli anni '30. Il termine integrale fa questa correzione da solo."),
            (clear_ghosts(), param("controller", "Kp", 4.0), param("controller", "u0", 9.81), play())),
        Step("Il bias sbaglia se cambia il carico", (
            "A 8 s il drone aggancia un carico di 0.5 kg: il bias fisso non basta più e l'offset ricompare. "
            "Un bias tarato a mano non si adatta: ecco perché serve l'integrale."),
            (freeze(), events(carico=(True, 8.0)), play())),
    ),
))

register(Scenario(
    key="pi", title="2. PI: l'integrale elimina l'offset",
    summary="Il termine integrale accumula l'errore finché la spinta non bilancia il peso.",
    steps=(
        Step("PI", (
            "Il termine I cresce finché c'è errore e si ferma quando vale esattamente il peso (≈ 9.8 N). "
            "L'errore a regime va a zero, ma la risposta oscilla: l'integrale aggiunge ritardo di fase."),
            BASE + (param("controller", "tipo", "PI"), duration(20.0), play())),
        Step("Ki più alto", (
            "Con Ki = 1.8 l'offset sparisce prima, ma le oscillazioni crescono: il drone ha poco attrito "
            "e il PI da solo smorza poco."),
            (freeze(), param("controller", "Ki", 1.8), play())),
        Step("Troppo integrale: instabilità", (
            "Con Ki = 3 il sistema diventa instabile (criterio di Routh: c·Kp deve superare m·Ki, cioè 2 > 3 è falso). "
            "Le oscillazioni crescono finché non intervengono suolo e saturazione."),
            (freeze(), param("controller", "Ki", 3.0), duration(30.0), play())),
        Step("L'integrale si adatta al carico", (
            "Torniamo a Ki = 1. A 10 s arriva il carico: il termine I sale di Δm·g ≈ 4.9 N e il drone "
            "riprende quota senza che nessuno ritocchi nulla."),
            (clear_ghosts(), param("controller", "Ki", 1.0), duration(25.0), events(carico=(True, 10.0)), play())),
    ),
))

register(Scenario(
    key="pid", title="3. PID: la derivata smorza",
    summary="La derivata agisce sulla velocità e frena il drone prima che superi il riferimento.",
    steps=(
        Step("PI di partenza", (
            "Riferimento: il PI con Kp = 4 e Ki = 1 oscilla parecchio prima di assestarsi."),
            BASE + (param("controller", "tipo", "PI"), duration(20.0), play())),
        Step("Aggiungiamo la D", (
            "Con Kd = 1 la derivata si oppone alla velocità: nel grafico dei contributi D è negativa "
            "mentre il drone sale e positiva mentre scende. Le oscillazioni si riducono."),
            (freeze(), param("controller", "tipo", "PID"), param("controller", "Kd", 1.0), play())),
        Step("Più derivata", (
            "Con Kd = 3 la risposta è quasi priva di sovraelongazione. Confronta le tre tracce: "
            "stesso P e I, cambia solo lo smorzamento."),
            (freeze(), param("controller", "Kd", 3.0), play())),
        Step("Troppa derivata", (
            "Con Kd = 8 il drone diventa lento e «pigro»: la D frena anche quando non serve, "
            "e amplifica il rumore (lo vedremo nella lezione 6)."),
            (freeze(), param("controller", "Kd", 8.0), play())),
    ),
))

register(Scenario(
    key="derivative_kick", title="4. Calcio derivativo",
    summary="Derivare l'errore al gradino produce un picco; derivare l'uscita no.",
    steps=(
        Step("Derivata sull'errore", (
            "Al gradino del riferimento l'errore salta di 10 m in un passo: la sua derivata è enorme "
            "e il comando non saturato (linea tratteggiata) schizza a ≈ 2000 N, cento volte la spinta massima. "
            "È il «calcio derivativo»."),
            BASE + (param("controller", "Tf", 0.0), param("controller", "deriv_su", "errore"), play())),
        Step("Derivata sull'uscita", (
            "Derivando −y invece di e, il salto del riferimento non passa dalla D: stesso smorzamento, "
            "nessun picco sul comando. Nella pratica industriale è la scelta standard."),
            (freeze(), param("controller", "deriv_su", "uscita"), play())),
    ),
))

register(Scenario(
    key="windup", title="5. Windup e anti-windup",
    summary="Quando l'attuatore satura l'integrale continua a crescere e provoca una grande sovraelongazione.",
    steps=(
        Step("Windup", (
            "Gradino grande, 0 → 15 m, con Ki = 2. La spinta satura a 20 N ma l'integrale continua a "
            "gonfiarsi (curva I): quando il drone raggiunge il riferimento la I è enorme e lo porta a 22 m, "
            "sovraelongazione ≈ 50 %."),
            BASE + (param("reference", "y_fin", 15.0), param("controller", "Ki", 2.0),
                    param("controller", "anti_windup", "nessuno"), play())),
        Step("Clamping", (
            "Con il clamping l'integrazione si ferma finché il comando è saturo e l'errore spinge oltre il limite. "
            "La I resta piccola, la sovraelongazione scende a ≈ 4 %."),
            (freeze(), param("controller", "anti_windup", "clamping"), play())),
        Step("Back-calculation", (
            "Con la back-calculation l'integrale viene «scaricato» in proporzione a u − u_nonsat con costante Tt. "
            "La sovraelongazione sparisce. Confronta le tre tracce e la tabella."),
            (freeze(), param("controller", "anti_windup", "backcalc"), param("controller", "Tt", 0.5), play())),
        Step("Tt grande", (
            "Con Tt = 3 s lo scarico è lento e l'effetto è intermedio: Tt regola quanto in fretta si "
            "recupera dalla saturazione."),
            (param("controller", "Tt", 3.0), play())),
    ),
))

register(Scenario(
    key="noise", title="6. Rumore di misura e filtro sulla derivata",
    summary="La derivata amplifica il rumore: il filtro del primo ordine la rende utilizzabile.",
    steps=(
        Step("Derivata pura con rumore", (
            "Misura di quota con rumore σ = 0.1 m e derivata senza filtro (Tf = 0): il comando è una "
            "sega dentata, i motori lavorerebbero in continuazione. La D deriva il rumore, non solo il moto."),
            BASE + (noise(0.1), param("controller", "Tf", 0.0), play())),
        Step("Filtro Tf = 0.1 s", (
            "Un filtro del primo ordine sulla derivata taglia le alte frequenze: il comando torna liscio, "
            "lo smorzamento resta quasi intatto."),
            (freeze(), param("controller", "Tf", 0.1), play())),
        Step("Filtro troppo lento", (
            "Con Tf = 0.5 s la derivata arriva in ritardo e smorza meno: ricompaiono le oscillazioni. "
            "Tf si sceglie come compromesso tra rumore e prontezza."),
            (freeze(), param("controller", "Tf", 0.5), play())),
    ),
))

register(Scenario(
    key="disturbances", title="7. Disturbi: raffica e carico",
    summary="Un disturbo impulsivo e uno costante mettono in luce la differenza tra P e PI.",
    steps=(
        Step("Solo P con bias", (
            "P con bias manuale tarato sul peso, quindi a regime sul riferimento. A 6 s una raffica "
            "verso il basso: il P recupera da solo, è un disturbo transitorio. A 12 s aggancia il carico: "
            "l'offset resta, è un disturbo costante."),
            BASE + (param("controller", "tipo", "P"), param("controller", "u0", 9.81), duration(20.0),
                    events(gust=(True, 6.0), carico=(True, 12.0)), play())),
        Step("PI", (
            "Con il PI la raffica si recupera e il carico viene assorbito dall'integrale, che sale di ≈ 4.9 N. "
            "Nessun bias da ritoccare."),
            (freeze(), param("controller", "tipo", "PI"), param("controller", "u0", 0.0), play())),
        Step("PID", (
            "Con la D il recupero è più rapido e con meno oscillazioni: la derivata reagisce alla velocità "
            "di caduta prima che l'errore diventi grande."),
            (freeze(), param("controller", "tipo", "PID"), play())),
    ),
))

register(Scenario(
    key="tuning", title="8. Tuning: Kp fino all'instabilità",
    summary="Aumentare Kp rende la risposta più rapida, poi più oscillante, poi satura.",
    steps=(
        Step("Kp = 2", (
            "Risposta lenta: tempo di salita ≈ 1.9 s. Il comando satura solo per un istante al gradino "
            "(il calcio derivativo della lezione 4). La sovraelongazione, ≈ 16 %, non viene dal P: con un P "
            "debole l'errore resta grande a lungo e l'integrale ha il tempo di accumularne troppo."),
            BASE + (param("controller", "Kp", 2.0), play())),
        Step("Kp = 6", (
            "Più rapido (salita ≈ 1.1 s) e, a sorpresa, con meno sovraelongazione (≈ 10 %) e assestamento "
            "≈ 3 s: il P più forte chiude l'errore prima che l'integrale si gonfi. Al decollo il comando "
            "resta saturo per circa un secondo."),
            (freeze(), param("controller", "Kp", 6.0), play())),
        Step("Kp = 15", (
            "Salita appena più rapida, ma aggressiva: sovraelongazione ≈ 30 %, il comando sbatte più volte "
            "sulla saturazione e la risposta oscilla. Il guadagno «giusto» "
            "è un compromesso tra velocità, sovraelongazione e sforzo dell'attuatore."),
            (freeze(), param("controller", "Kp", 15.0), play())),
        Step("PI instabile", (
            "PI con Ki = 6: il criterio di Routh fallisce e le oscillazioni crescono a ogni ciclo. "
            "Suolo e saturazione le limitano, ma il drone non si assesta mai."),
            (clear_ghosts(), param("controller", "tipo", "PI"), param("controller", "Kp", 4.0),
             param("controller", "Ki", 6.0), duration(30.0), play())),
    ),
))

register(Scenario(
    key="tracking", title="9. Inseguimento di rampa e sinusoide",
    summary="Il riferimento non è sempre un gradino: come insegue il drone un segnale che cambia?",
    steps=(
        Step("Rampa con PI", (
            "Riferimento a rampa, 1 m/s fino a 10 m. Durante la salita il drone resta indietro, poi "
            "l'errore va a zero: con l'integratore del controllore e quello del sistema (velocità → posizione) "
            "l'anello è di tipo 2 e insegue la rampa senza errore a regime."),
            BASE + (reference("ramp"), param("reference", "slope", 1.0), param("reference", "y_fin", 10.0),
                    param("controller", "tipo", "PI"), duration(20.0), play())),
        Step("Rampa con PID", (
            "Con la D l'inseguimento è più pulito: meno oscillazioni all'arrivo."),
            (freeze(), param("controller", "tipo", "PID"), play())),
        Step("Sinusoide lenta", (
            "Sinusoide di periodo 6 s attorno a 10 m: il drone insegue con un piccolo ritardo di fase e "
            "un'ampiezza leggermente ridotta. La tabella mostra l'errore quadratico medio."),
            (clear_ghosts(), reference("sine"), param("reference", "period", 6.0), param("reference", "amp", 3.0),
             play())),
        Step("Sinusoide veloce", (
            "Periodo 2 s: il ritardo cresce e l'ampiezza crolla. Il sistema ha una banda passante: "
            "oltre una certa frequenza il controllore non riesce più a seguire il riferimento."),
            (freeze(), param("reference", "period", 2.0), play())),
    ),
))

register(Scenario(
    key="feedforward", title="10. Feed-forward: anticipare invece di correggere",
    summary="Il feedback reagisce all'errore; il feed-forward usa il modello per agire prima che l'errore compaia.",
    steps=(
        Step("PID senza feed-forward", (
            "PID con clamping (lezione 5), gradino 0 → 10 m, carico a 10 s. Al decollo il comando satura, poi "
            "l'integrale deve costruire da solo i 9.8 N che bilanciano il peso, a Ki = 1 N/s: la salita è lenta "
            "(tempo di salita ≈ 1.8 s, assestamento ≈ 9 s). Al carico il drone cala di ≈ 1.4 m e la I risale "
            "piano verso 14.7 N. In tabella l'assestamento vale ≈ 17 s: il calo al carico fa uscire di nuovo "
            "il drone dalla fascia del 2 % e il conto riparte da lì."),
            BASE + (param("controller", "anti_windup", "clamping"), param("controller", "ff", "nessuno"),
                    param("controller", "m_hat", 1.0), param("controller", "c_hat", 0.5),
                    param("controller", "ff_carico", False),
                    duration(20.0), events(carico=(True, 10.0)), play())),
        Step("Feed-forward della gravità", (
            "Il controllore conosce il modello e aggiunge m̂·g = 9.81 N prima ancora di vedere un errore: è il "
            "bias u₀ della lezione 1, ma calcolato dal modello. La I non deve più costruire il peso (curva I "
            "vicina a zero), il tempo di salita scende a ≈ 1.2 s e l'assestamento del gradino a ≈ 4.7 s. Il calo al "
            "carico però è quasi identico (≈ 1.2 m): quello l'FF non lo conosce, e in tabella l'assestamento "
            "torna a ≈ 16 s."),
            (freeze(), param("controller", "ff", "gravita"), play())),
        Step("Compensare un disturbo misurato", (
            "Se il drone misura il carico agganciato (una cella di carico sul gancio), l'FF salta subito di "
            "Δm·g = 4.9 N nell'istante dell'aggancio. Il calo di quota sparisce, la I resta a zero e in tabella "
            "l'assestamento torna a ≈ 4.7 s. "
            "Un disturbo che si può misurare non si aspetta: si compensa."),
            (freeze(), param("controller", "ff_carico", True), play())),
        Step("Sinusoide con il solo feedback", (
            "Sinusoide di periodo 5 s attorno a 10 m, FF della sola gravità. Il drone insegue con ≈ 0.3 s di "
            "ritardo e un'ampiezza del 30 % maggiore del riferimento: siamo vicini al picco di risonanza "
            "dell'anello chiuso. Il P lavora tra −6 e +6 N per stare dietro al riferimento."),
            (clear_ghosts(), param("plant", "carico", False), events(),
             param("controller", "ff_carico", False),
             reference("sine"), param("reference", "mean", 10.0), param("reference", "amp", 3.0),
             param("reference", "period", 5.0), play())),
        Step("Inversione del modello", (
            "u_ff = m̂·r̈ + ĉ·ṙ + m̂·g è la spinta che, secondo il modello, serve per compiere esattamente quel "
            "moto. Ritardo e sovra-ampiezza spariscono, l'errore va a zero dopo il transitorio iniziale e il P "
            "resta quasi fermo: il feed-forward fa il lavoro, il feedback corregge solo i residui. Al gradino "
            "non funzionerebbe: r̈ sarebbe un impulso."),
            (freeze(), param("controller", "ff", "modello"), play())),
        Step("Solo feed-forward, modello sbagliato", (
            "Drone vero da 1.3 kg, modello ancora a 1 kg, feedback spento (P con Kp = 0): resta il solo FF, "
            "cioè un controllo in anello aperto. La spinta media è 9.8 N contro un peso di 12.8 N: il drone "
            "saltella al suolo e non arriva mai a quota. Il feed-forward è cieco, non vede l'errore."),
            (clear_ghosts(), param("plant", "m", 1.3), param("controller", "tipo", "P"),
             param("controller", "Kp", 0.0), play())),
        Step("Feedback + feed-forward", (
            "Riaccendiamo il PID con lo stesso modello sbagliato. Il drone decolla e insegue la sinusoide; "
            "l'integrale si assesta a ≈ 3 N, esattamente i 0.3 kg·g che l'FF ignorava. "
            "Il feed-forward anticipa ciò che si conosce, il feedback corregge ciò che non si conosce."),
            (freeze(), param("controller", "tipo", "PID"), param("controller", "Kp", 4.0), play())),
    ),
))

# Stato di partenza del forno: esperimento, PID "industriale" (derivata sull'uscita, clamping),
# gradino 20 → 30 °C. Il forno parte in equilibrio alla temperatura iniziale.
BASE_FORNO = (
    plant("forno"),
    param("plant", "K", 0.5), param("plant", "tau", 8.0), param("plant", "tau_h", 2.0),
    param("plant", "L", 1.0), param("plant", "Pmax", 100.0), param("plant", "T0", 20.0),
    param("plant", "q_door", 30.0), param("plant", "sportello", False),
    noise(0.0),
    controller("pid"),
    param("controller", "tipo", "PID"),
    param("controller", "Kp", 4.0), param("controller", "Ki", 1.0), param("controller", "Kd", 2.0),
    param("controller", "Tf", 0.05), param("controller", "u0", 0.0),
    param("controller", "deriv_su", "uscita"), param("controller", "anti_windup", "clamping"),
    param("controller", "Tt", 0.5), param("controller", "ff", "nessuno"),
    reference("step"),
    param("reference", "t0", 1.0), param("reference", "y_ini", 20.0), param("reference", "y_fin", 30.0),
    mode("esperimento"), speed(1.0), duration(40.0), events(),
    clear_ghosts(),
)

# Numeri letti dalla curva di reazione del forno di default (lezione 11) e dal test del
# guadagno critico (lezione 12); le tabelle di Ziegler-Nichols sono in forma Kp, Ti, Td e
# qui convertite nella forma parallela del PID: Ki = Kp/Ti, Kd = Kp·Td.
ZN_L, ZN_T, ZN_K = 2.0, 12.5, 0.5
ZN_OPEN_KP = round(1.2 * ZN_T / (ZN_K * ZN_L), 1)          # 15.0
ZN_OPEN_KI = round(ZN_OPEN_KP / (2 * ZN_L), 2)             # 3.75
ZN_OPEN_KD = round(ZN_OPEN_KP * 0.5 * ZN_L, 1)             # 15.0
KU, PU = 22.0, 8.4
ZN_CL_KP, ZN_CL_KI, ZN_CL_KD = round(0.6 * KU, 1), round(1.2 * KU / PU, 2), round(0.075 * KU * PU, 1)
TL_KP = round(0.45 * KU, 1)
TL_KI, TL_KD = round(TL_KP / (2.2 * PU), 2), round(TL_KP * PU / 6.3, 1)

register(Scenario(
    key="zn_open", title="11. Forno: identificazione e Ziegler-Nichols in anello aperto",
    summary="Dalla risposta al gradino in anello aperto si leggono tre numeri, e dai tre numeri i guadagni.",
    steps=(
        Step("Curva di reazione", (
            "Un piccolo forno da laboratorio (i tempi sono compressi: qui i secondi valgono minuti). "
            "Feedback spento, P con Kp = 0, e 40 W di potenza costante da 20 °C. La temperatura sale a S e "
            "si assesta a ≈ 40 °C: è un processo autoregolante. Il tratto piatto iniziale viene dal ritardo "
            "della sonda e dall'inerzia del riscaldatore. Il drone non si sarebbe mai fermato."),
            BASE_FORNO + (param("controller", "tipo", "P"), param("controller", "Kp", 0.0),
                          param("controller", "u0", 40.0), param("reference", "y_fin", 20.0), play())),
        Step("La tangente: L, T, K", (
            "Tangente nel punto di massima pendenza: incontra il valore iniziale a L ≈ 2 s, il ritardo "
            "apparente, e raggiunge il valore finale dopo T ≈ 12.5 s, la costante di tempo. Il guadagno "
            "statico è K = Δy/Δu = 20 °C / 40 W ≈ 0.5 °C/W. Tre numeri letti dal grafico: il modello del forno."),
            (overlay("tangente", du=40.0), play())),
        Step("Tabella di Ziegler-Nichols (anello aperto)", (
            f"PID: Kp = 1.2·T/(K·L) ≈ {ZN_OPEN_KP:g} W/°C, Ti = 2L = 4 s → Ki = Kp/Ti ≈ {ZN_OPEN_KI:g}, "
            f"Td = L/2 = 1 s → Kd = Kp·Td ≈ {ZN_OPEN_KD:g}. Gradino 20 → 30 °C: sovraelongazione ≈ 28 %, "
            "assestamento ≈ 14 s. Ziegler-Nichols punta a un rapporto di decadimento di 1/4: risposta pronta "
            "ma con sovraelongazione. Al gradino il riscaldatore satura per qualche secondo."),
            (clear_ghosts(), param("controller", "tipo", "PID"), param("controller", "u0", 0.0),
             param("controller", "Kp", ZN_OPEN_KP), param("controller", "Ki", ZN_OPEN_KI),
             param("controller", "Kd", ZN_OPEN_KD), param("reference", "y_fin", 30.0), play())),
        Step("Stesso PID, sistema diverso", (
            "I guadagni del drone (Kp = 4, Ki = 1, Kd = 2) sul forno: sovraelongazione ≈ 43 % e quasi 40 s "
            "per assestarsi. Non esiste una taratura buona in assoluto, esiste una taratura buona per quel "
            "sistema, e la si ricava dal suo modello."),
            (freeze(), param("controller", "Kp", 4.0), param("controller", "Ki", 1.0),
             param("controller", "Kd", 2.0), play())),
    ),
))

register(Scenario(
    key="zn_closed", title="12. Forno: Ziegler-Nichols in anello chiuso",
    summary="Si alza Kp finché l'oscillazione non si smorza più: guadagno e periodo critici danno i guadagni.",
    steps=(
        Step("Solo P, Kp = 10", (
            "Forno in equilibrio a 50 °C: il bias u₀ = 60 W tiene il punto di lavoro. Gradino di 1 °C con solo "
            "P, Kp = 10 W/°C: un solo picco, poi si assesta con l'errore residuo del solo P. "
            "La prova consiste nell'alzare Kp finché l'oscillazione non si smorza più."),
            BASE_FORNO + (param("plant", "T0", 50.0), param("controller", "tipo", "P"),
                          param("controller", "Kp", 10.0), param("controller", "u0", 60.0),
                          param("reference", "y_ini", 50.0), param("reference", "y_fin", 51.0),
                          duration(50.0), play())),
        Step("Kp = 15: oscillazione smorzata", (
            "Tre picchi, ognuno ≈ 36 % del precedente, periodo ≈ 9.7 s. Il rapporto fra due picchi "
            "consecutivi è il rapporto di decadimento: sotto 1 l'oscillazione muore."),
            (freeze(), param("controller", "Kp", 15.0), overlay("periodo"), play())),
        Step("Kp = 22: guadagno critico", (
            f"Con Kp = Ku ≈ {KU:g} W/°C l'oscillazione si mantiene: picchi tutti uguali ogni Pu ≈ {PU:g} s. "
            "Nessuna saturazione, è un'oscillazione lineare al limite di stabilità. Guadagno critico e periodo "
            "critico sono i due numeri della tabella di Ziegler-Nichols in anello chiuso."),
            (freeze(), param("controller", "Kp", KU), overlay("periodo"), play())),
        Step("Kp = 30: instabile", (
            "Sopra Ku i picchi crescono a ogni ciclo finché il riscaldatore satura fra 0 e 100 W: l'anello è "
            "instabile e sopravvive solo grazie alla saturazione. Su un forno vero la prova si ferma prima."),
            (freeze(), param("controller", "Kp", 30.0), overlay("periodo"), play())),
        Step("Tabella di Ziegler-Nichols (anello chiuso)", (
            f"PID: Kp = 0.6·Ku ≈ {ZN_CL_KP:g}, Ti = Pu/2 = 4.2 s → Ki ≈ {ZN_CL_KI:g}, Td = Pu/8 = 1.05 s → "
            f"Kd ≈ {ZN_CL_KD:g}. Gradino 20 → 30 °C: sovraelongazione ≈ 28 %, assestamento ≈ 16 s. Quasi gli "
            "stessi guadagni della tabella in anello aperto (lezione 11): due strade, lo stesso modello."),
            (clear_ghosts(), param("plant", "T0", 20.0), param("controller", "u0", 0.0),
             param("controller", "tipo", "PID"), param("controller", "Kp", ZN_CL_KP),
             param("controller", "Ki", ZN_CL_KI), param("controller", "Kd", ZN_CL_KD),
             param("reference", "y_ini", 20.0), param("reference", "y_fin", 30.0), play())),
        Step("Tyreus-Luyben: la variante prudente", (
            f"Kp = 0.45·Ku ≈ {TL_KP:g}, Ti = 2.2·Pu → Ki ≈ {TL_KI:g}, Td = Pu/6.3 → Kd ≈ {TL_KD:g}: nessuna "
            "sovraelongazione ma assestamento ≈ 27 s e integrale lento. Ziegler-Nichols è aggressivo per "
            "costruzione: in pratica si parte da lì e si riduce Kp del 30-50 %, oppure si usa Tyreus-Luyben "
            "dove la sovraelongazione costa."),
            (freeze(), param("controller", "Kp", TL_KP), param("controller", "Ki", TL_KI),
             param("controller", "Kd", TL_KD), play())),
    ),
))
