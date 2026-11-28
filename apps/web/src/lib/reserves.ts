export type ReserveStatus = {
  configured: boolean; valid: boolean; covered: boolean; sequence: bigint; validUntil: bigint;
  effectiveReserve: bigint; supply: bigint; minCoverageBps: bigint; required: bigint; maxIssuable: bigint;
};

export type ReserveEvent = {
  currency: string; name: string; sequence: bigint; block: bigint; index: number;
  issuedAt?: bigint; validUntil?: bigint; reserve?: bigint; hash?: `0x${string}`;
};
