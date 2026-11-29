// Resultados da rodada Prover-1 (docs/reviews/round-prover-1.md). Atualize os dois juntos.
// `checked` exclui a checagem envfreeFuncsStaticCheck. Uma regra só conta como provada quando a sanidade também passa.
const report = (job: string) => `https://app.certora.com/orgs/9hf4jivvte/jobs/${job}/report`;

export const proverRuns = [
  { conf: 'currency.conf', scene: 'Moeda tokenizada', commit: 'cd7e59a', proven: 25, checked: 57, report: report('e21f86eb-1bce-4aca-bc0d-eedca28bfd15') },
  { conf: 'share.conf', scene: 'Cotas', commit: 'cd7e59a', proven: 20, checked: 37, report: report('653eee99-2b99-40bf-a04b-bad542193277') },
  { conf: 'market.conf', scene: 'Mercado secundário', commit: '51b1906', proven: 8, checked: 31, report: report('5e97d5dc-4f19-4e6b-a626-22561c87f02b') },
  { conf: 'settlement.conf', scene: 'Atomicidade e SEC-1', commit: 'cd7e59a', proven: 1, checked: 3, report: report('7ceed6a3-0b00-4ab4-afcc-3f78dafc0064') },
  { conf: 'oracle.conf', scene: 'Oráculo de reservas', commit: 'cd7e59a', proven: 7, checked: 20, report: report('9a660df8-0223-4894-bc2d-0e97a7198458') },
  { conf: 'identity.conf', scene: 'Identidade', commit: 'cd7e59a', proven: 9, checked: 11, report: report('89a8baf2-9177-4d24-a3ef-e364859b31c4') },
] as const;

export const proverMutants = { killed: 3, total: 8 };
