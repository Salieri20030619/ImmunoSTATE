"""One sample is a set of cells from one donor. No positional ordering."""
import torch
from torch import nn
from state.tx.models.utils import get_transformer_backbone


class ImmunoSTATE(nn.Module):
    """D0 states (N, 50) -> future states (N, 50), with optional paired BCR."""

    def __init__(self, receptor_dim=0):
        super().__init__()
        width = 32 if receptor_dim else 64
        self.tr, dim = get_transformer_backbone("llama", dict(
            bidirectional_attention=True, vocab_size=1, hidden_size=width,
            intermediate_size=3 * width, num_hidden_layers=1,
            num_attention_heads=4, num_key_value_heads=4,
            max_position_embeddings=16384, attention_dropout=0.0,
        ))
        if dim != width or type(self.tr.rotary_emb).__name__ != "NoRoPE":
            raise RuntimeError("Expected the STATE bidirectional set backbone without RoPE")
        self.rna = nn.Sequential(nn.Linear(50, dim), nn.GELU(), nn.Linear(dim, dim))
        self.norm = nn.LayerNorm(dim)
        self.out = nn.Sequential(nn.LayerNorm(dim), nn.Linear(dim, 50))
        if receptor_dim:
            self.mark = nn.Linear(1, dim, bias=False)
            self.rec = nn.Linear(receptor_dim, dim, bias=False)
            self.gate = nn.Linear(2 * dim, 1)

    def forward(self, x, mask=None, receptor=None):
        h = self.rna(x)
        if hasattr(self, "rec"):
            if mask is None or mask.shape != (len(x), 1) or receptor is None:
                raise ValueError("Expected paired indicator and row-aligned receptor features")
            h = h + self.mark(mask)
            b = self.rec(receptor)
            gate = torch.sigmoid(self.gate(torch.cat([h, b], dim=1)))
            h = h + mask * gate * b
        elif mask is not None or receptor is not None:
            raise ValueError("Unexpected receptor input")
        states = self.tr(inputs_embeds=self.norm(h)[None], use_cache=False)
        return x + self.out(states.last_hidden_state[0])


def build(arm, receptor_dim, seed):
    torch.manual_seed(seed)
    if arm in ("RO", "AO"):
        from .official import official_st
        return official_st()
    return ImmunoSTATE(receptor_dim)


def forward(model, arm, x, mask=None, table=None):
    """Use the same receptor branch size for all three Wang ablations."""
    if arm in ("RO", "AO"):
        inputs = dict(ctrl_cell_emb=x, pert_emb=x.new_ones(len(x), 1))
        return model(inputs, padded=False)
    if arm == "RI":
        return model(x)
    if arm == "rna":
        mask = torch.zeros_like(mask)
    if arm in ("rna", "mask"):
        table = torch.zeros_like(table)
    if arm not in ("rna", "mask", "table"):
        raise ValueError("Unknown comparison")
    return model(x, mask, table)
