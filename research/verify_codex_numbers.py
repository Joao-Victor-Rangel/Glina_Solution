"""Verificacao independente (Claude) dos numeros da analise economica do Codex.

So biblioteca padrao. Rodar: python research/verify_codex_numbers.py
Cada linha compara o valor recalculado com o valor publicado no documento.
"""
from decimal import Decimal as D, getcontext

getcontext().prec = 28
C = D("0.01")
checks = []


def check(name, got, expected, tol=D("0.005")):
    ok = abs(D(got) - D(expected)) <= tol
    checks.append(ok)
    print(f"{'OK ' if ok else 'ERRO'} {name}: calculado={D(got).quantize(D('0.0001'))} publicado={expected}")


# 6.1
Q, x = D(100), D(6)
B, V = Q * D("6.20"), Q * D("5.80") * (1 - D("0.05"))
P, F = D("5.85"), D("5.85")
check("B", B, "620")
check("V", V, "551")
check("comprador paga", Q * P + F, "590.85")
check("economia comprador", B - Q * P - F, "29.15")
check("ganho vendedor", Q * P - V, "34")
check("soma usuarios + tarifa = B - V", (B - Q * P - F) + (Q * P - V) + F, "69")
check("teto de P com tarifa", (B - F) / Q, "6.1415", D("0.00001"))

# 2. margens por ponta e tarifa de indiferenca
m_b = B - Q * x
m_v = Q * x - V
check("m_b", m_b, "20")
check("m_v (spread 20 + penalidade 29)", m_v, "49")
k_I = D(2)
alpha_max = (F - k_I) / (m_b + m_v)
check("alpha maximo com F=5,85", alpha_max * 100, "5.58", D("0.01"))
K50 = k_I + D("0.5") * (m_b + m_v)
check("K com alpha=50%", K50, "36.50")
check("K com alpha=100%", k_I + m_b + m_v, "71")

# 3.1 Nash a tres partes, pesos iguais
Z = (B - V) - K50
g = Z / 3
F_star = K50 + g
P_star = (V + g) / Q
check("Z", Z, "32.50")
check("ganho de cada parte", g, "10.8333", D("0.0001"))
check("F*", F_star, "47.3333", D("0.0001"))
check("P*", P_star, "5.618333", D("0.000001"))
principal, fee = (Q * P_star).quantize(C), F_star.quantize(C)
check("principal em centavos", principal, "561.83")
check("comprador paga (centavos)", principal + fee, "609.16")
check("ganho comprador (centavos)", B - principal - fee, "10.84")
check("ganho vendedor (centavos)", principal - V, "10.83")
check("ganho instituicao (centavos)", fee - K50, "10.83")

# 3.2 lider com demanda uniforme em [0, 69]: max (1 - F/69)(F - K)
best = max((D(i) / 100 for i in range(0, 6901)), key=lambda f: (1 - f / 69) * (f - K50))
check("tarifa do lider (grade de centavos)", best, "52.75", D("0.01"))

# 4. cambio futuro
fwd = x * D("1.10") / D("1.04")
net = Q * fwd * (1 - D(1) / 30)
pv = net / D("1.10")
check("cotacao a termo", fwd, "6.346153", D("0.000001"))
check("valor bruto em 1 ano", Q * fwd, "634.62")
check("liquido futuro", net, "613.46")
check("valor presente", pv, "557.69")
check("desagio temporal", net - pv, "55.77")
check("esperar vs resgatar agora", pv - V, "6.69")
check("ganho de vender a 585 vs esperar", Q * P - pv, "27.31")
for spot, exp in (("5.40", "474.55"), ("6.80", "597.58")):
    check(f"VP sem hedge a {spot}", Q * D(spot) * (1 - D(1) / 30) / D("1.10"), exp)
check("VP com 104 EUR", D(104) * fwd * (1 - D(1) / 30) / D("1.10"), "580.00")

print(f"\n{sum(checks)}/{len(checks)} conferem")
raise SystemExit(0 if all(checks) else 1)
