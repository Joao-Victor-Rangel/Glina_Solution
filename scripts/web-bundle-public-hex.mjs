// SHA-256 (base64) de hex p?blicos da build, normalizados sem 0x e em min?sculas.
// Fontes das vers?es do lockfile: @noble/curves 1.9.1, ox 0.14.67 e viem 2.58.8.
// Atualize apenas ap?s confirmar a origem p?blica de cada valor novo.
const approved = {
  "@noble/curves/src/secp256k1.ts": [
    "0rtddY45FaxGf9/HcW6IbneayTWYI2idv0h2Mgp4qJA=",
    "F1db9XbuYpJPtIkdkOmkXt13Tn/kZck21PR9EHF4ufE=",
    "Fseoz/c5ZDHEDc6ABYFUuy0MM7wpTTe6b5Jx278aLK0=",
    "FyrWjpH2fyJb3a2Qy52aD7WZ5wfUInajJH3kCcBSBr4=",
    "L0gdLe8DYFIM47btInkMYICHMGsynsQYfW0Nx8/b83I=",
    "PStB05j29x+9YEjEMZCSFgQOni0IpoOtAR89UKc87iI=",
    "UNiKWAVJ7ywMO6Yp3Q7uBXDSp/NP8Yl7kOXHv3sT1PQ=",
    "aoKAvRgaGg72lsAAQ5uvjRLfPn8j2H9C9o7Fm2YFgBY=",
    "arqWopfvi1TmxUCpHNBfMFBjG7nmUdj4/9aIegPqIA8=",
    "bPBs1pPMSriz8v0HUpE25JR6unNwwYKJx47ponAeIrQ=",
    "i+RxkiWJHAAlTKorBdpFD/+PeFbHD5orjbaM15FDsdk=",
    "iaRXHeHRYFyjcmgqNFdWXPv1MBOVi1osSHfv9BJN1sw=",
    "krWqtrKvgTeO8rYXa6Rz/IokZJ1pNwgOf+Ejp3u/fiY=",
    "lzRp9kI6ztnkVzCaa00Q5ctJfXXjtIxZ4M/ckxe7w2c=",
    "tszYINp2ikav63zKvk/2TQlUMCfDXgVh+z/D8EHHfxw=",
    "vx3c24JrzjqsBfQ659/ZvYabKPCXg0FULQ02XK6eF8w=",
    "w4bY6NBzQvLjnhicjmxXuyBbs3P+TjpvaUBKi7dntBc="
  ],
  "ox/core/AbiEvent.ts": [
    "2qWqsgj0QM6dN4eSmezdxch6F9KdLq0eQURCDvWPYyM=",
    "KqZ0ysFanp9o5rkJ3HoTyDmFbPHLwldCiv1god9YaeU=",
    "PWtwhNk80GozXCSkeGekAwVda9dWr4UUWHNEMxP8zRc=",
    "Xl98JM2v6bwz4+3xbL5AaMeVjaxadcFX4HcAvAEdXO4=",
    "YOBb0bGVry+UES+nGXpciCiQWIQM58bflpN1a8YlD1U=",
    "hDTT5Dz2IQ1Lmim682bG6UBYDLGlS9af021XyzOpVZM=",
    "hiZlfK7GzrbevduyUxH8fEHBrqk+fzn/ou9E96JkQs8=",
    "m3puBYdSyRHeS9yg+laC1C7ffJnLt+FtX9WNt6jHBBs=",
    "nvDvxbEfBlmeVLzZGzyZAsmSlAJnneGwQ6C2KARm5GU=",
    "s6ZhYckM1uWWNgLn9Ri3hMAyc+MmRAfIDd3oZlQK/JQ=",
    "td5f6LPkBksD5SS4+8/o6O3ajXcr9Jbxxfk0LFQFXnI="
  ],
  "ox/index.ts": [
    "0voBybUGqF98k1qRv+RT09rCleoCzV1jL6XeIjAMsBY=",
    "4K+WMjqvManE+LwDarLBuSoVxyk3dxv3m1M1sVhzJqg=",
    "4t1hNLYJGVaEnNMqE93iPBrDRotXYUz1Pz3ZNEbDGsc=",
    "nPSe6qpFvZa9R88s/q6w35a4KJcUTI21IcwTMMxJV2E="
  ],
  "viem/utils/encoding/toHex.ts": [
    "6Oyl2UjkUP0C0ZEiyfHEh+XQ6yo8zLJ1M6AiT+k9bAw=",
    "oon1dvJCsrkjnwd7i3HWBUawCm86bgYF4ck3WmI+kHQ=",
    "rm5xvGPArIpuThejgVeaQFjIs06GRU0jFY0hOd9Xo2o="
  ],
  "ox/core/Hash.ts": [
    "5Dd/FfolV1lI354gHMIs0WOhkD9QwsAkLBQ/XA0KdgE=",
    "7i3fLUT5gNV4kR8SKi5ZJ+WtXPtUWx/lGP5Bz6dn8v0="
  ],
  "ox/core/Authorization.ts": [
    "XqiU5zZpAcMHNQ2MkkdHspfL9Va9vnIyAAE46nNzxsM=",
    "YnvyUz9wRXHBojCQDbgab/JDrIwIgcmg5Sj/MIzFtz4="
  ],
  "viem/utils/signature/serializeSignature.ts": [
    "UupeJg8I2HldfaXkJ3oG7dQc7GJGN7Oi6TDwqmAO7RM=",
    "ythBDgyPyF7iDeIyvlfQASSCalcM4RTksR72tY0H294="
  ],
  "ox/core/Ens.ts": [
    "7DQ1yjRf5nHOo41lDrlI8YYWB11wJoA+jCHniXuUb7k="
  ],
  "viem/constants/bytes.ts": [
    "IOiXbb9sl+FsmrWgC0DOEILTBZ7AI0VBRKTWeHVDgJ0="
  ],
  "viem/utils/ens/namehash.ts": [
    "adefC/KWOdyLb8Tmo/p4b16/40WWa/Ns4+47PS4hZOQ="
  ],
  "ox/erc8010/SignatureErc8010.ts": [
    "nDAvSyTLcWnk9Un/0PRJpF86PXExco5+x6sbkJ7I7d8="
  ],
  "viem/actions/wallet/sendCalls.ts": [
    "ROACFfRyzdi4gPFGElLamvarjw7moOesAp6V/h8inAo="
  ],
  "viem/utils/abi/parseEventLogs.ts": [
    "iZJUVpNGElVlRql2FBbWmmrfYv5b1nJX39S6uUItrw0="
  ],
  "viem/clients/decorators/public.ts": [
    "xpyeD9ZAA8boLDQNw7TMRZDAkkVuoxVbHBLndyPgQCY="
  ]
};

export const approvedHex = new Set(Object.values(approved).flat());
