def _carregar_ou_inicializar(self):
    self.vocab = Vocabulario()
    self.rede = _RedeSylpf(len(self.vocab))
    self.otimizador = torch.optim.Adam(self.rede.parameters(), lr=self.lr)

    cam_modelo = self.dir / "modelo.pt"
    cam_mem = self.dir / "memoria.json"

    if cam_modelo.exists() and cam_mem.exists():
        try:
            ckpt = torch.load(cam_modelo, map_location="cpu")
            # rebuild vocab from saved if size differs
            self.rede.load_state_dict(ckpt["modelo"])
            self.otimizador.load_state_dict(ckpt["otimizador"])
            with open(cam_mem, encoding="utf-8") as f:
                d = json.load(f)
            self.estado = EstadoAfetivo(**d["estado"])
            self.memoria = [Episodio(**e) for e in d["memoria"]]
            self.contador = d.get("contador", 0)
        except Exception:
            pass
    self.rede.train()