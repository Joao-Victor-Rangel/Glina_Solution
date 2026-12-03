// Jobs finais da rodada Prover-2 (docs/reviews/round-prover-2.md). Atualize os dois juntos.
// O mercado combina o job de market.conf com market-pendentes.conf e market-atomicidade.conf, que usam o mesmo spec.
// `checked` exclui a checagem envfreeFuncsStaticCheck. Uma regra só conta como provada quando a sanidade também passa.
const report = (job: string) => `https://app.certora.com/orgs/9hf4jivvte/jobs/${job}/report`;

export const proverRuns = [
  { conf: 'currency.conf', scene: 'Moeda tokenizada', commit: '2d43cc3', proven: 25, checked: 58, report: report('e1a8e656-c64b-4772-aa55-660140c1fad1') },
  { conf: 'share.conf', scene: 'Cotas', commit: '2d43cc3', proven: 35, checked: 38, report: report('43bde9a8-2ce4-4425-a6a7-5c09ae9ffd77') },
  { conf: 'market.conf', scene: 'Mercado secundário', commit: 'ecb58af', proven: 7, checked: 31, report: report('3d5b2458-a838-40ae-be67-aaa180679c06') },
  { conf: 'settlement.conf', scene: 'Atomicidade e SEC-1', commit: 'e911276', proven: 2, checked: 3, report: report('9f1cf362-b360-4e42-a516-05bcf2e7ecb9') },
  { conf: 'oracle.conf', scene: 'Oráculo de reservas', commit: 'b73ca34', proven: 16, checked: 20, report: report('467ee5f1-6b11-4be2-a2e4-5c981aba78c1') },
  { conf: 'identity.conf', scene: 'Identidade', commit: 'cd7e59a', proven: 9, checked: 11, report: report('89a8baf2-9177-4d24-a3ef-e364859b31c4') },
] as const;

export const proverMutants = { killed: 6, total: 8 };
