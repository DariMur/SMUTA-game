import {sqliteTable,text,integer} from 'drizzle-orm/sqlite-core';
export const sessions=sqliteTable('sessions',{code:text('code').primaryKey(),owner:text('owner').notNull(),creation:text('creation').notNull().unique(),version:integer('version').notNull(),data:text('data').notNull(),expires:integer('expires').notNull()});
export const limits=sqliteTable('limits',{key:text('key').primaryKey(),count:integer('count').notNull(),expires:integer('expires').notNull()});
