import {sqliteTable,text,integer,primaryKey} from 'drizzle-orm/sqlite-core';
export const sessions=sqliteTable('sessions',{code:text('code').primaryKey(),owner:text('owner').notNull(),creation:text('creation').notNull().unique(),version:integer('version').notNull(),data:text('data').notNull(),expires:integer('expires').notNull()});
export const limits=sqliteTable('limits',{key:text('key').primaryKey(),count:integer('count').notNull(),expires:integer('expires').notNull()});
// Per-player rows live outside the session blob so that joins and votes are
// small writes instead of full rewrites of the ~40 KB scenario document.
export const members=sqliteTable('members',{code:text('code').notNull(),player:text('player').notNull(),joinedAt:integer('joined_at').notNull()},t=>({pk:primaryKey({columns:[t.code,t.player]})}));
export const votes=sqliteTable('votes',{code:text('code').notNull(),round:integer('round').notNull(),player:text('player').notNull(),choice:integer('choice').notNull(),revision:integer('revision').notNull()},t=>({pk:primaryKey({columns:[t.code,t.round,t.player]})}));
export const heartbeat=sqliteTable('heartbeat',{code:text('code').primaryKey(),lastSeen:integer('last_seen').notNull(),expires:integer('expires').notNull()});
