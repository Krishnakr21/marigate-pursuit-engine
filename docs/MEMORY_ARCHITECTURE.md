# Memory

Agents keep nothing between runs. Each run loads the account from the database, and the result is saved there. The
database is the only memory the app relies on.

`app/memory/` also contains two classes that **nothing in the app calls**. Only their tests use them:

| Class | Meant for |
|---|---|
| `WorkingMemory` | State of a workflow while it runs |
| `SessionMemory` | History of interactions with a person, kept for 24 hours by default |

Both use Redis when it is reachable and a dictionary in the process when it is not. The Docker setup starts Redis, but
the app works the same without it.
