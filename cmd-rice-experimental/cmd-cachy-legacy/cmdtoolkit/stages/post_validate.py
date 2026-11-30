from cmdtoolkit.stages import Stage


class PostValidateStage(Stage):
    name = "post_validate"
    label = "Post-install repository and policy validation"
    order = 120

    def run(self):
        return self.application.verification.validate(self.application.effective_stage_map)
