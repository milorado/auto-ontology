// @vitest-environment jsdom
// SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { act, createElement, useLayoutEffect } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cancelChat, streamChat, watchChat } from '@/api/chat';
import { useChat } from './useChat';

vi.mock('@/api/chat', () => ({ cancelChat: vi.fn(), streamChat: vi.fn(), watchChat: vi.fn() }));
vi.mock('@/api/conversations', () => ({ conversationsApi: {}, toConversation: vi.fn() }));

let chat: ReturnType<typeof useChat>;
let root: Root;
const Harness = () => {
	const state = useChat();
	useLayoutEffect(() => {
		chat = state;
	});
	return null;
};
const events = () => vi.mocked(streamChat).mock.calls.at(-1)![1];

beforeEach(async () => {
	vi.resetAllMocks();
	vi.stubGlobal('IS_REACT_ACT_ENVIRONMENT', true);
	root = createRoot(document.createElement('div'));
	await act(async () => root.render(createElement(Harness)));
});

afterEach(async () => {
	await act(async () => root.unmount());
	vi.unstubAllGlobals();
});

it.each([
	'Unauthorized',
	'Forbidden',
	'Server responded with 503',
	'Failed to fetch',
	'Conversation in progress',
])('returns the draft after pre-stream refusal: %s', async (message) => {
	await act(async () => {
		const outcome = chat.sendMessage('unsent', 'A');
		events().onError({ type: 'error', message });
		expect(await outcome).toBe(false);
	});
	expect(chat.messages).toEqual([]);
	expect(chat.isLoading).toBe(false);
	if (message === 'Conversation in progress') expect(watchChat).toHaveBeenCalled();
	else expect(chat.submissionError).toBe(message);
});

it('keeps the accepted turn when an error arrives after stream start', async () => {
	await act(async () => {
		const outcome = chat.sendMessage('accepted', 'A');
		events().onStart?.();
		events().onError({ type: 'error', message: 'Agent unavailable' });
		expect(await outcome).toBe(true);
	});
	expect(chat.messages.map((m) => m.content)).toEqual(['accepted', 'Agent unavailable']);
	expect(chat.submissionError).toBeNull();
});

it('does not send or restore a stale draft when leaving while a previous cancel is pending', async () => {
	let release = () => {};
	vi.mocked(cancelChat).mockReturnValue(
		new Promise<void>((done) => {
			release = done;
		}),
	);
	await act(async () => {
		const first = chat.sendMessage('first', 'A');
		events().onStart?.();
		await first;
		chat.stopGeneration();
		const queued = chat.sendMessage('second', 'A');
		chat.clearConversation();
		expect(await queued).toBeNull();
		release();
	});
	expect(streamChat).toHaveBeenCalledTimes(1);
	expect(chat.messages).toEqual([]);
	expect(chat.isLoading).toBe(false);
});

it('settles a detached request and ignores its late callbacks during a different run', async () => {
	await act(async () => {
		const original = chat.sendMessage('old', 'A');
		const stale = events();
		chat.clearConversation();
		expect(await original).toBeNull();
		const current = chat.sendMessage('current', 'B');
		events().onStart?.();
		expect(await current).toBe(true);
		stale.onResult({ type: 'result', answer: { response: 'obsolete' } });
		stale.onError({ type: 'error', message: 'stale error' });
		stale.onCharts?.({ type: 'charts', content: 'stale chart' });
		stale.onSql?.({ type: 'sql', node: 'db', sql: 'old SQL' });
		stale.onDone?.();
	});
	expect(chat.messages.map((m) => m.content)).toEqual(['current']);
	expect(chat.isLoading).toBe(true);
	expect(chat.liveSql).toBeNull();
});
