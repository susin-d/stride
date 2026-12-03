# UX-11 data handling review

Internal draft for the production operator and legal reviewer. The public Privacy and Terms pages require approval before publication.

| Data | Repository evidence | Production evidence to confirm |
|---|---|---|
| Account identity and sessions | Stride issues signed session tokens for email and Google sign-in. The browser stores the token and account metadata. [Auth routes](../server/app/api/routes/auth) · [Browser auth storage](../website/src/lib/authStorage.js) | Active auth providers, session controls, retirement of any legacy Firebase flows, and log retention |
| Workspace records and files | SQL repositories persist accounts, tasks, projects, documents, settings, integrations, and linked records. Workspace file storage and SQL metadata are handled separately. [Schema](../sql/schema.sql) · [Workspace file repository](../server/app/repositories/workspace_files.py) | Production database, filesystem or object storage providers, backup locations, encryption controls, and access controls |
| Gmail | OAuth requests mailbox modification, which supports message reads, sends, and label or Trash changes. OAuth credentials are encrypted before storage. Disconnect deletes Stride's saved connection record. [Gmail routes](../server/app/api/routes/gmail.py) · [Gmail service](../server/app/services/google_gmail.py) | Provider grant revocation, retention for message-derived tasks and schedules, operational logs, and backup expiry |
| Google Calendar and Chat | Calendar read access is the default and event-write access is selected by configuration. Google Chat requests space, membership, and message access. [Calendar routes](../server/app/api/routes/google_calendar.py) · [Chat routes](../server/app/api/routes/google_chat.py) | Deployed Calendar configuration, Chat token handling, revocation behavior, and retained event or message data |
| GitHub, Drive, and Contacts | Each connector defines its own scopes; GitHub requests profile and repository access. [GitHub routes](../server/app/api/routes/github.py) · [Drive routes](../server/app/api/routes/google_drive.py) · [Contacts routes](../server/app/api/routes/google_contacts.py) | Active connectors, which records remain after disconnect, and how users revoke provider access |
| Account deletion | Settings calls the account deletion route. The repository deletes the account and walks an explicit list of known user collections. [Account route](../server/app/api/routes/auth/account.py) · [Deletion repository](../server/app/repositories/account_deletion.py) | Coverage of files, scheduler data, sessions, backups, logs, provider data, and deletion timelines |

Before approval, reconcile the current Privacy page's Firebase, hosting, TLS, encryption, and deletion claims against production evidence. Record the verified facts, the production operator, the legal reviewer, and the approval date. Use feature-specific descriptions for OAuth access and distinguish removing a connection in Stride from revoking permissions at the provider.

## Draft public wording for review

**Account access.** You can sign in to Stride with email or Google. Stride uses a session token to keep you signed in on your device.

**Connected accounts.** You choose which accounts to connect. Gmail access lets Stride display, send, and organize messages. Google Calendar access lets Stride display events, and some deployments may also request event-editing access. Google Chat access lets Stride show spaces and membership and work with messages. Google Drive access lets you browse and import files. GitHub access lets Stride import repository and profile information.

**Disconnecting.** You can remove connections from Stride in Settings. To manage a provider's authorization, review connected apps and permissions in that provider's account settings. Tasks, schedules, and other records created from an integration can remain in your Stride workspace after you disconnect it.

**Account deletion.** You can request deletion through Settings → Account. The production operator must confirm the record categories covered and the retention periods for backups, logs, and other records before this section is published.
