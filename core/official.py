"""Full-rank comparison using the installed arc-state implementation."""
import contextlib
import io

from state.tx.models.state_transition import StateTransitionPerturbationModel


def official_st():
    with contextlib.redirect_stdout(io.StringIO()):
        return _build()


def _build():
    # Gene-output configuration keeps signed PC coordinates in the latent forward
    # path. Its auxiliary gene decoder is frozen and not used by our loss.
    model = StateTransitionPerturbationModel(
        input_dim=50, output_dim=50, hidden_dim=64, pert_dim=1, batch_dim=None,
        dropout=0.0, lr=3e-4, batch_size=1, embed_key="X_pca",
        gene_dim=2000, hvg_dim=2000, output_space="gene",
        decoder_cfg=dict(latent_dim=50, gene_dim=2000, hidden_dims=[1024, 1024, 512],
                         dropout=0.1, residual_decoder=False),
        cell_set_len=16384, loss="energy", distributional_loss="energy",
        predict_residual=True, n_encoder_layers=1, n_decoder_layers=1,
        confidence_token=False, use_basal_projection=True, batch_encoder=False,
        use_batch_token=False, mask_attn=False, transformer_backbone_key="llama",
        transformer_backbone_kwargs=dict(
            bidirectional_attention=True, vocab_size=1, hidden_size=64,
            intermediate_size=214, num_hidden_layers=1, num_attention_heads=4,
            num_key_value_heads=4, max_position_embeddings=16384, head_dim=16,
            attention_dropout=0.0, use_cache=False,
        ),
    )
    model.gene_decoder.requires_grad_(False)
    if sum(p.numel() for p in model.parameters() if p.requires_grad) != 64306:
        raise RuntimeError("Unexpected official ST architecture. Check arc-state version.")
    return model
