CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO metadata (key, value) VALUES ('revision', lower(hex(randomblob(16))));

CREATE TABLE records (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE events (id TEXT PRIMARY KEY, seq INTEGER NOT NULL, payload TEXT NOT NULL);

CREATE TABLE backup_records (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
CREATE TABLE backup_events (id TEXT PRIMARY KEY, seq INTEGER NOT NULL, payload TEXT NOT NULL);
