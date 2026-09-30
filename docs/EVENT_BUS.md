# Event bus

`app/events/bus.py` is an in-memory publish and subscribe bus. **Nothing subscribes to it yet.** The agents call each
other directly, and the live stream does not use it.

| Event | Published when |
|---|---|
| `company.research.requested` | A pursuit starts its research |
| `company.research.completed` | The brief is ready |
| `lead.scoring.completed` | The account is scored |
| `outreach.approval.requested` | A pursuit has a draft for review |
| `outreach.approved` | A reviewer approves |
| `outreach.rejected` | A reviewer rejects |

## Behaviour for subscribers

- **Duplicates:** an event with an ID the bus has already seen is ignored.
- **Retries:** a handler that fails is retried three times, after about 0.2, 0.4 and 0.8 seconds plus a little random
  delay.
- **Dead letters:** after that, the event goes to `dead_letter_queue`. It has no replay function.
- **Lifetime:** everything is in memory and is lost on restart.

Publishing waits for all handlers to finish, so a slow handler would slow down the request.
The event fields are defined in `app/events/schemas.py`.
