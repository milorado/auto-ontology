// SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { resolveUser } from './resolve-user';

const api = vi.hoisted(() => ({
	headers: vi.fn(),
	getSession: vi.fn(),
	verifyApiKey: vi.fn(),
	oauth2UserInfo: vi.fn(),
	verifyBearer: vi.fn(),
	email: vi.fn(),
	subject: vi.fn(),
	byId: vi.fn(),
}));
vi.mock('next/headers', () => ({ headers: api.headers }));
vi.mock('@/auth/auth', () => ({ auth: { api } }));
vi.mock('@/auth/bearer', () => ({ verifyBearer: api.verifyBearer }));
vi.mock('@/lib/prisma', () => ({
	getPrisma: () => ({
		user: { findFirst: api.email, findUnique: api.byId },
		account: { findFirst: api.subject },
	}),
}));

const base = { id: 'local-admin', role: 'admin' };
const states = [
	{ description: 'permanent ban', banned: true, banExpires: null, allowed: false },
	{
		description: 'temporary ban',
		banned: true,
		banExpires: new Date('2100-01-01'),
		allowed: false,
	},
	{ description: 'expired ban', banned: true, banExpires: new Date('2000-01-01'), allowed: true },
	{ description: 'not banned', banned: false, banExpires: null, allowed: true },
];

describe.each(['session', 'API key', 'OAuth', 'SSO email', 'SSO subject'])(
	'%s identity',
	(path) => {
		beforeEach(() => {
			vi.resetAllMocks();
		});

		it.each(states)('$description', async ({ banned, banExpires, allowed }) => {
			const row = { ...base, banned, banExpires };
			// Return only selected fields, as Prisma does. A missing ban projection
			// must make these tests fail rather than being hidden by a generous mock.
			const project = (select: Record<string, boolean>) =>
				Object.fromEntries(Object.entries(row).filter(([field]) => select[field]));
			api.getSession.mockResolvedValue(path === 'session' ? { user: row } : null);
			const token =
				path === 'API key'
					? 'auto_ontology_fixture'
					: path === 'OAuth'
						? 'opaque'
						: 'a.b.c';
			api.headers.mockResolvedValue(
				new Headers(path === 'session' ? {} : { authorization: 'Bearer ' + token }),
			);
			api.verifyApiKey.mockResolvedValue({ valid: true, key: { referenceId: base.id } });
			api.oauth2UserInfo.mockResolvedValue(Response.json({ sub: base.id }));
			api.verifyBearer.mockResolvedValue(
				path.startsWith('SSO') ? { email: 'a@example.test', subject: 'external' } : null,
			);
			api.byId.mockImplementation(({ select }) => project(select));
			api.email.mockImplementation(({ select }) =>
				path === 'SSO email' ? project(select) : null,
			);
			api.subject.mockImplementation(({ select }) => ({ user: project(select.user.select) }));

			expect(await resolveUser()).toEqual(allowed ? base : null);
			if (path === 'SSO email') expect(api.subject).not.toHaveBeenCalled();
		});
	},
);
