# Campaign Generator

Milestone 28 turns the earlier Studio Shot Director into a persistent multi-shot campaign workflow.

## Goals

A campaign shares the same subject and optional garment/style references across an ordered shot list. FashionLab increments a shared seed deterministically and keeps each shot as an independent result so one failed frame does not erase successful frames.

Built-in starter shots:

1. Front
2. Three-quarter
3. Full body
4. Sitting
5. Walking
6. Profile
7. Product detail

Campaigns may contain 1–24 shots.

## Consistency modes

`shared_sources` reuses the original subject, garment, pose/style inputs for every frame.

`reference_chain` additionally supplies the previous successful frame as the next shot's visual reference. This is a continuity aid only. It does not guarantee pixel-identical identity, garment construction, logos, or background details because those properties remain model dependent.

## Python

```python
from fashionlab import FashionLab
from fashionlab.campaigns import CampaignRequest, DEFAULT_CAMPAIGN_SHOTS
from fashionlab.studio import StudioRequest

lab = FashionLab()
run = lab.generate_campaign(
    CampaignRequest(
        base=StudioRequest(
            person="person.jpg",
            garment="jacket.png",
            prompt="premium editorial launch campaign",
            seed=1200,
        ),
        shots=DEFAULT_CAMPAIGN_SHOTS,
        base_seed=1200,
    )
)
```

## CLI

```bash
fashionlab campaign \
  --person person.jpg \
  --garment jacket.png \
  --prompt "premium editorial launch campaign" \
  --seed 1200 \
  --consistency reference_chain \
  --output-dir campaign-output
```

Use repeated `--shot "Front" --shot "Profile"` arguments to generate a subset of the default shot list.

## API

- `GET /api/v1/campaigns/presets`
- `GET /api/v1/campaigns`
- `GET /api/v1/campaigns/{run_id}`
- `GET /api/v1/campaigns/{run_id}/outputs/{shot_index}`
- `POST /api/v1/campaigns`

The POST endpoint queues the complete campaign as one FashionLab job while still preserving per-shot completion/failure state inside the campaign record.

## Storage

Campaign records live under:

```text
<FASHIONLAB_DATA_DIR>/campaigns/<run-id>/
  campaign.json
  outputs/
```

Only generated frames and campaign metadata are persisted by this subsystem. Input persistence continues to follow the surrounding project/workflow rules.
