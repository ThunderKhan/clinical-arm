# Clinical ARM demonstration

1. Follow the [setup instructions](../README.md#run-locally) before recording. Verify that /health reports ready. Keep the original adapter ZIP intact.
2. Show the cohort manifest and the split. Show training.json and adapter_config.json in a separate extracted copy of the adapter. Point out the training and validation counts, loss by epoch and saved safetensors file.
3. Choose a public, text-based protocol outside the training and development studies. Verify the trial ID against the manifest. Upload it in Studio, select v3 and run Study title live. A full 13-field run took about 10.6 minutes per PDF at the median in the paired CPU benchmark.
4. Open a citation, compare the value and scope with the source, then show the raw JSON. Review a field and export the correction separately. Explain any unknowns. Label any prerecorded full run clearly.
5. Show the [paired results](RESULTS.md). Explain why an exact quote can support the wrong field and why the weighted candidate was kept out of Studio.

The synthetic walking example can illustrate the interface. Use a new protocol for the live inference requirement.
