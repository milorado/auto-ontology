// SPDX-FileCopyrightText: Copyright (c) 2024-2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

// Better Auth expires a temporary ban once its deadline has passed. Read the
// current account status; the lifetime of an independent credential can be longer.
export const isAccountBanned = (user: { banned?: boolean | null; banExpires?: Date | null }) =>
	Boolean(user.banned && !(user.banExpires && user.banExpires.getTime() < Date.now()));

export const identitySelect = { id: true, role: true, banned: true, banExpires: true } as const;

export const activeIdentity = (
	user: {
		id: string;
		role: string | null;
		banned: boolean | null;
		banExpires: Date | null;
	} | null,
) => (user && !isAccountBanned(user) ? { id: user.id, role: user.role } : null);
