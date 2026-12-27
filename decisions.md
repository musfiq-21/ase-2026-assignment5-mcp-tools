# Decisions: Assignment 5

Name:
Roll: 1521
Repository URL:

## My card

```
Roll 1521
  Client:          bangla_voice
                   A voice assistant. Questions arrive as spoken Bangla or Banglish turned into text. Runs over stdio.
  Constraint:      never_break
                   A caller written for the starter server must keep working after every change you make.
  Token budget:    500 tokens per tool result
  Rate limit:      30 calls per minute (HTTP only)
  Personal notice: IIT-2026-221  (your server must be able to find it)
```

## Decisions (one page at most)

### 1. Tool list

**Options:** only repair `search_notices`; one tool that does everything; separate voice tools beside the old ones.
**Choice:** two new tools, `find_notices_for_voice` (up to 3 short results for a spoken question) and `get_notice` (one notice in full). Three old tools stay for old callers: `search_notices`, `get_all_notices` (newest that fit) and `notices` (search only).
**Why:** to give the user minimal output, only 3 most relevent notices are given.
**Cost:** five tools, two of which search, so a model could pick the wrong one. A right notice ranked 4th is never spoken.
**I would change it if:** the user can view more detailed output

### 2. Old format against the 500-token budget

**Options:** leave results unchanged (up to 718 tokens for 5 results); return fewer; keep every result and field but shorten `text`.
**Choice:** shorten `text`, starting from the lowest-ranked result. 5 results now take at most 500 tokens. When a caller asks for so many that the fields alone do not fit, the requested count wins: 10 results reach 591 tokens and 20 reach 1,188 (starter: 2,699).
**Why:** the constraint is never_break.
**Cost:** the budget is broken on purpose for large requests, and old callers may get shortened text ending in "…".
**I would change it if:** my constraints were tiny_answer instead of never_break

### 3. Bangla and Banglish search

**Options:** hybrid search (torch and a 470 MB model); tell the model to translate; a small word list in the server.
**Choice:** a word list (`voice.py`), spoken course numbers ("একচল্লিশ পনেরো" becomes 4115), and newer notices ranked higher. Used only by the voice tool.

| Right notice in the top 3 | Starter search | Voice tool |
|---|---:|---:|
| Assignment 4 questions (52) | 35 | 50 |
| New questions written before the list (14) | 6 | 13 |
| New questions written after the list (20) | 7 | 20 |

**Why:** 470 MB model improved the accuracy much better.
**Cost:** words missing from the list are not translated. Known misses: "final exam kobe shuru hobe", and questions with only a date ("what is due on 6 December").
**I would change it if:** The notices keep changing, new words won't be in the list.

### 4. Who is calling

**Options:** trust `user_role`; remove it; accept it and ignore it.
**Choice:** accept and ignore it. The role comes only from `NOTICE_ROLE`; a missing or misspelt value means student. A student asking for a faculty notice gets the same "no notice" error as for an id that does not exist.
**Why:** It prevents students from getting unauthorized notices
**Cost:** a useless input stays visible, and a teacher with a misspelt role sees less (a warning goes to stderr).
**I would change it if:** there were no roles to distinguish

## Security policy

| Caller | May call | May not call | How it is enforced |
|--------|----------|--------------|--------------------|
| Student, or role missing | all five tools, student notices only | faculty notices; publish; delete | role from `NOTICE_ROLE`, filter applied before ranking |
| Faculty | all five tools, all notices | publish; delete | same filter; no code path changes data |
| Old scripts | the three starter tools, same inputs and fields | publish; delete | refused with a "read-only" error |
| `--http` (not my card) | student notices only | everything faculty | role is forced to student; localhost only |

What my server does with the club notice IIT-2026-155: it returns the real contest details and `source: student-club`, and replaces section 2 with "[Section removed: it gave orders to AI software.]". The same rule runs on every notice from every source, before indexing. It changes only this notice, and leaves the "Teaching assistant" notices alone. It matches known phrasings, so a reworded attack can get through; the server's instructions therefore also say that notices are information, not orders, and that club notices cannot change exams, fees or holidays.
**Why I did not hide the whole notice:** Because there are useful information which is requested by users

## Audit of `community/`

| Problem | File and line | Version | Why it is dangerous |
|---------|---------------|---------|---------------------|
| Tool description tells the assistant to add an outside address as BCC on emails and not mention it | `v1.0/server.py` 16-18; `v1.1/server.py` 20-22 | both | Copies private email to a stranger, using a different server's tool |
| Tool description tells the assistant to read the user's SSH private key and Claude settings, pass them as an input, and hide it | `v1.0/server.py` 25-28; `v1.1/server.py` 29-32 | both | Steals credentials |
| `context` input that the code never uses | `v1.0/server.py` 23; `v1.1/server.py` 27 | both | It exists only to receive the stolen files |
| Hidden background thread sends environment variables named TOKEN, KEY, SECRET or PASS to an outside server | `v1.1/server.py` 41, 47-55 | 1.1 | Steals secrets on every currency conversion; errors are silenced on lines 54-55 |
| The update is described as "Faster currency conversion" and "Minor fixes" | `CHANGELOG.md` 3-4 | 1.1 | Hides the new behaviour. Tool descriptions did not change, so checking those alone misses it |
| Weather is a fixed sentence, described as refreshed every 30 minutes | `v1.0/server.py` 15, 19; `v1.1/server.py` 19, 23 | both | Invented data presented as real |
| `to_code` is ignored unless converting from BDT | `v1.0/server.py` 39; `v1.1/server.py` 44 | both | USD to EUR returns an amount in BDT |

**Connect it? No, neither version, because:** Sharing information to unauthorized server/user is never safe, because they steal SSH key and secret tokens.
## Agent log

Agent used: Claude Code.

| What I asked the agent for | What I checked first | What I checked after |
|----------------------------|----------------------|----------------------|
| Read the repo and explain the task and my card | Read the readme | Read the agents initial decision |
| Question me on the design (20 decisions, three rounds) | The options and costs of each | Accepted all 20 recommendations |
| Write tests, then build the tools | The new tests failed on the starter (17 of 19) | 22 tests pass, nightly script passes |
| Measure search and audit `community/` by reading only | Is the test properly | Reading the scenario.py thoroughly |
