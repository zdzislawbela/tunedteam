# Kroki CLI

Dokument roboczy do przerabiania. Część 1 to **docelowy** przebieg, część 2 to to, co trzeba zmienić w kodzie.
Tego przebiegu `bin/tunedteam` jeszcze nie robi.

## 1. Jak ma być

### 1.1. Start: `tunedteam`

Zespół działa w sesji tmux, więc zamknięcie terminala go nie zamyka. Ponowne `tunedteam` w tym samym folderze
podłącza Cię z powrotem. Rozmawiasz tylko z dyrektorem, a on tworzy specjalistów, gdy jest dla nich praca.

| Krok | Pytanie lub akcja | Wybór (domyślny pogrubiony) |
|---|---|---|
| 1 | Folder projektu | bieżące repo, ostatnie projekty, repa z `~/repos`, własna ścieżka |
| 2 | Propozycje konfiguracji (codzienna aktualizacja Claude Code) | tylko gdy dotyczy |
| 3 | Czy zespół już działa? | tak: podłącza się i kończy pytania |
| 4 | Konto Claude | pytanie tylko przy więcej niż jednym koncie |
| 5 | Inne repa w zespole | zapamiętane dla projektu |
| 6 | Maksymalna liczba otwartych specjalistów | wybór ←/→ (1–12), domyślnie **6** |
| 7 | Najwyższy model, który dyrektor może wybrać (modele zawsze dobiera dyrektor) | **Opus**, Fable |
| 8 | Czy Mac ma nie zasypiać (`caffeinate`)? | tak / nie |
| 9 | Zapisy do bazy i deploye przez MCP | **pytaj za każdym razem**, pełne prawa (tylko staging) |
| 10 | Które MCP włączamy dyrektorowi? | lista z konfiguracji Claude lub z projektu (jeszcze nie wdrożone) |
| 11 | Czy dyrektor mówi na głos, gdy ma pytanie? | tak / nie |
| 12 | Kolor zespołu | pierwszy wolny lub ostatni wybór (działa w każdym terminalu, maluje go tmux) |

Potem CLI:

1. zapisuje `config.json` w `~/.tunedteam/teams/<repo>/` (w katalogu domowym, nie w repo),
2. otwiera sesję tmux z oknem `director` (zawsze Opus),
3. **nie** otwiera specjalistów: dyrektor dodaje ich w miarę potrzeb,
4. otwiera Twoje zakładki z `~/.tunedteam/tabs` i `Terminal`.

Usuwamy: zakładkę lazygit (przy wielu worktree słabo pokazuje całość) i tryb „testuj i naprawiaj”.

### 1.2. Uruchomienie specjalisty

Dyrektor spawnuje agenta z zestawem:

- skille,
- MCP,
- uprawnienia,
- worktree,
- model,
- agent: Claude Code, później też Codex lub agent od Google.

Specjalista dostaje też polecenie: gdy skończy albo czegoś mu brakuje, raportuje do dyrektora.

### 1.3. Praca

1. Dyrektor dostaje konkretny i dopracowany prompt.
2. Dzieli go na zadania, tworzy specjalistę i jego zestaw.
3. Specjalista dostaje worktree i robi `tunedteam report start`.
4. Specjalista pracuje, sprawdza całość przez `tunedteam check`, merguje, usuwa worktree i gałąź.
5. Specjalista robi `tunedteam done`: jego okno startuje od nowa z czystym kontekstem.

### 1.4. Cykl życia specjalisty

| Zdarzenie | Co się dzieje |
|---|---|
| jest zadanie, nie ma wolnego, limit niepełny | dyrektor tworzy nowego specjalistę |
| jest zadanie, jest wolny | dyrektor zmienia mu zestaw (restart z nowymi ustawieniami) |
| limit pełny i wszyscy zajęci | zadanie czeka |
| koniec zadania (`tunedteam done`) | czysty kontekst, okno czeka na kolejne |
| zamknięcie zespołu (`close-all`, `off`) | zamyka całą sesję tmux |

Pojedynczych specjalistów nie ubijamy: bezczynne okno prawie nie zużywa tokenów. Zestaw zmieniamy tylko
wolnemu, bo restart w trakcie zadania gubi kontekst.

## 2. Co trzeba zmienić w kodzie

### 2.1. CLI

- `start`: nowe pytania z tabeli, bez lazygit i trybu „gdy nie ma co robić”, bez otwierania specjalistów.
- `add`: przyjmuje zestaw, pilnuje limitu i zapamiętuje zestaw dla okna, żeby przetrwał `restart`.
- `set` (nazwa robocza, rozszerzenie `model`): zmienia zestaw wolnego specjalisty.
- `launch`: przekazuje zestaw do agenta. Do sprawdzenia: `--plugin-dir`, `--mcp-config` z
  `--strict-mcp-config`, osobny `--settings`.
- `done`: czyści zestaw przypisany do zadania.
- `status`: pokazuje zestaw okna obok modelu.
- `roles/director.md`: kiedy tworzyć i modyfikować specjalistów, jak dobrać zestaw.

### 2.2. Prawa dyrektora: co da się wymusić

| Prawo | Dziś | Jak wymusić |
|---|---|---|
| scalanie | instrukcja w roli | reguły uprawnień Claude Code |
| push do main | instrukcja („Ty” albo zespół) | reguły uprawnień, ochrona gałęzi na GitHubie |
| tworzenie PR | nie ma takiej opcji | reguła na `gh pr create` |
| podmiana rekordów w bazie | listy ask/deny, da się je obejść | użytkownik bazy tylko do odczytu |

### 2.3. Różni agenci

1. Wydzielić „adapter agenta”, na początek tylko Claude.
2. Dodać własne wiadomości (np. `tunedteam send`), bo `SendMessage` działa tylko w Claude Code.
3. Dodać Codexa jako drugi adapter i sprawdzić na jednym prostym zadaniu.

### 2.4. Pomiar: ile tokenów oszczędzamy

Bezczynne okno nie powinno zużywać tokenów, więc samo tworzenie na żądanie daje głównie oszczędność RAM.
Tokeny może oszczędzić ograniczenie specjalisty do potrzebnych skilli i MCP. Koszt może wzrosnąć przez pracę
dyrektora przy składaniu zestawów.

**Jak mierzyć.** A to dzisiejsze podejście, B nowe.

- Te same 5–10 zadań, z tego samego commita, w obu wariantach.
- Te same modele i ta sama liczba równoległych zadań.
- Źródło: pole `usage` w transkryptach (`<konto>/projects/**/*.jsonl`), dyrektor, specjaliści i subagenci
  razem. Każdą odpowiedź liczyć raz (po id wiadomości).
- Osobno: `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`.
- Wynik: tokeny na zmergowane zadanie i na zmienioną linię, osobno dla dyrektora i specjalistów.
- Dodatkowo: tokeny pierwszego zapytania specjalisty (tyle kosztuje sam start z zestawem).
- Jakość: czy każde zadanie przeszło `tunedteam check` i ile razy trzeba było poprawiać.
- Każdy wariant powtórzyć co najmniej 2–3 razy, bo rozrzut między przebiegami bywa duży.

**Wariant A zmierzyć przed zmianami w kodzie**, żeby mieć punkt odniesienia.

### 2.5. Ustalone i otwarte

Ustalone (wdrożone):

- [x] Merguje dyrektor, jeden specjalista naraz: specjalista pisze „ready to merge: gałąź, commit”, czeka na „go”,
  po merge'u pisze „merged”. Bardzo krótka komunikacja, żeby scalenia się nie nałożyły.
- [x] Release tylko gdy właściciel powie „release”. Dyrektor sam z siebie tego nie robi. Pytanie o to na starcie zniknęło.
- [x] Specjalista dostaje przy spawnowaniu tylko włączone przez dyrektora pluginy (`tunedteam add --plugins A,B`).
  Lista pochodzi z konta (`tunedteam skills`), nie trzeba jej ręcznie wgrywać.
- [x] Specjalista bez wyboru nie dostaje nic dodatkowego: pluginy (także `@synced`) wyłączone, skille z claude.ai
  i własne wyłączone (`skillOverrides`), MCP wyłączone (`deniedMcpServers`, `ENABLE_CLAUDEAI_MCP_SERVERS=false`).
  Dyrektor daje to, czego wymaga zadanie: `tunedteam add --plugins A,B --mcp C,D`.
- [x] Pojedyncze skille z pluginu: kopia pluginu z linków, tylko z wybranymi skillami, przez `--plugin-dir`.
- [x] vercel tylko u dyrektora. Dyrektor startuje z vercel i MCP projektu, poszerza przez `tunedteam kit director`.
- [x] `tunedteam kit NAZWA --plugins A --mcp B`: zmiana zestawu w trakcie, restart z `--resume` (ta sama rozmowa).

Otwarte:

- [ ] Praca na scalanie do głównej gałęzi czy na gałęzie do PR? Tryb PR zmienia też `done`, który dziś wymaga
  zmergowanej gałęzi.
- [ ] Zapisy do bazy: zostaje „pytaj za każdym razem” / „pełne prawa”? (Jak to działa: patrz odpowiedź w rozmowie.)
