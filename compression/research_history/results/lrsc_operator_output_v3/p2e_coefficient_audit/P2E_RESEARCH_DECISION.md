# LRSC V3-P2E — Research Decision

Status: DEVELOPMENT DIAGNOSTIC VERIFIED
Decision: CLOSE XOR-COEFFICIENT-PREDICTION BRANCH
Codec candidate: NOT FROZEN
Final holdout: NOT EVALUATED

## Findings

Development cases: 64
LRSC sparse cases: 32
Generic sparse cases: 32

Original coefficient payload: 2196 bytes
Estimated XOR+zlib payload: 2808 bytes
Additional estimated bytes: 612
Payload wins: 0 / 64

LRSC observed XOR bits/pair: 6.652956298200514
LRSC shuffled bits/pair: 6.144240038560412

Generic observed XOR bits/pair: 6.232758620689655
Generic shuffled bits/pair: 6.1354391163793105

## Interpretation

The proposed adjacent-coefficient XOR predictor does
not improve the tested FP16 coefficient payloads.

The earlier run-length savings remain valid development
observations, explained by support clustering.

No unique LRSC compression advantage is established.

## Decision

Preserve P2B, P2C, P2D and P2E unchanged.

Do not build a new XOR+zlib coefficient codec.

Do not evaluate either reserved final holdout.

Future experiments require a clearly specified
new mechanism and fair generic controls.
