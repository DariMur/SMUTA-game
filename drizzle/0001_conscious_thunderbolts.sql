CREATE TABLE `heartbeat` (
	`code` text PRIMARY KEY NOT NULL,
	`last_seen` integer NOT NULL,
	`expires` integer NOT NULL
);
--> statement-breakpoint
CREATE TABLE `members` (
	`code` text NOT NULL,
	`player` text NOT NULL,
	`joined_at` integer NOT NULL,
	PRIMARY KEY(`code`, `player`)
);
--> statement-breakpoint
CREATE TABLE `votes` (
	`code` text NOT NULL,
	`round` integer NOT NULL,
	`player` text NOT NULL,
	`choice` integer NOT NULL,
	`revision` integer NOT NULL,
	PRIMARY KEY(`code`, `round`, `player`)
);
--> statement-breakpoint
CREATE INDEX `members_code` ON `members` (`code`);
--> statement-breakpoint
CREATE INDEX `votes_code_round` ON `votes` (`code`, `round`);
--> statement-breakpoint
INSERT OR IGNORE INTO `members` (`code`, `player`, `joined_at`)
SELECT s.code, je.value, 0
FROM (SELECT code, data FROM sessions WHERE json_valid(data)) s, json_each(json_extract(s.data, '$.members')) je
WHERE json_type(s.data, '$.members') = 'array';
--> statement-breakpoint
INSERT OR IGNORE INTO `votes` (`code`, `round`, `player`, `choice`, `revision`)
SELECT s.code, json_extract(s.data, '$.round'), jv.key, json_extract(jv.value, '$.choice'), json_extract(jv.value, '$.revision')
FROM (SELECT code, data FROM sessions WHERE json_valid(data)) s, json_each(json_extract(s.data, '$.votes')) jv
WHERE json_type(s.data, '$.votes') = 'object';
--> statement-breakpoint
INSERT OR IGNORE INTO `heartbeat` (`code`, `last_seen`, `expires`)
SELECT code, COALESCE(json_extract(data, '$.lastSeen'), 0), expires
FROM sessions WHERE json_valid(data);
