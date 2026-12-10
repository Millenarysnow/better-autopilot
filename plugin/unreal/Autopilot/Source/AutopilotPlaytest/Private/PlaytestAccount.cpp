#include "PlaytestAccount.h"

namespace
{
	FString StringOf(const TSharedPtr<FJsonObject>& Json, const TCHAR* Field)
	{
		FString Value;
		if (Json.IsValid()) Json->TryGetStringField(Field, Value);
		return Value.TrimStartAndEnd();
	}

	bool IsType(const TSharedPtr<FJsonObject>& Json, const TCHAR* Type)
	{
		return Json.IsValid() && StringOf(Json, TEXT("type")) == Type;
	}

	TArray<TSharedPtr<FJsonObject>> ObjectsOf(const TSharedPtr<FJsonObject>& Json, const TCHAR* Field)
	{
		TArray<TSharedPtr<FJsonObject>> Result;
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Json.IsValid() || !Json->TryGetArrayField(Field, Values) || !Values) return Result;
		for (const TSharedPtr<FJsonValue>& Value : *Values)
		{
			const TSharedPtr<FJsonObject>* Object = nullptr;
			if (Value.IsValid() && Value->TryGetObject(Object) && Object && Object->IsValid()) Result.Add(*Object);
		}
		return Result;
	}

	TArray<FString> TextsOf(const TSharedPtr<FJsonObject>& Json, const TCHAR* Field)
	{
		TArray<FString> Result;
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!Json.IsValid() || !Json->TryGetArrayField(Field, Values) || !Values) return Result;
		for (const TSharedPtr<FJsonValue>& Value : *Values)
		{
			FString Text;
			if (Value.IsValid() && Value->TryGetString(Text) && !Text.TrimStartAndEnd().IsEmpty()) Result.AddUnique(Text.TrimStartAndEnd());
		}
		return Result;
	}

	bool BoolOf(const TSharedPtr<FJsonObject>& Json, const TCHAR* Field, bool bDefault)
	{
		bool Value = bDefault;
		if (Json.IsValid()) Json->TryGetBoolField(Field, Value);
		return Value;
	}
}

namespace PlaytestAccount
{
	EPlaytestAccountKind UsageKind(const FPlaytestAccount& Account)
	{
		return Account.bKnown && Account.Mode == TEXT("own_keys") ? EPlaytestAccountKind::OwnKeys : EPlaytestAccountKind::NotSetUp;
	}

	bool ParseAccount(const TSharedPtr<FJsonObject>& Message, FPlaytestAccount& Out)
	{
		if (!IsType(Message, TEXT("account"))) return false;
		FPlaytestAccount Account;
		Account.bKnown = true;
		Account.Mode = StringOf(Message, TEXT("mode")).ToLower();
		if (Account.Mode != TEXT("own_keys")) Account.Mode = TEXT("none");
		const TSharedPtr<FJsonObject>* Jev = nullptr;
		if (Message->TryGetObjectField(TEXT("jev"), Jev) && Jev && Jev->IsValid())
		{
			(*Jev)->TryGetBoolField(TEXT("configured"), Account.bJevConfigured);
			Account.JevProvider = StringOf(*Jev, TEXT("provider"));
			Account.JevBaseUrl = StringOf(*Jev, TEXT("base_url"));
			Account.JevModel = StringOf(*Jev, TEXT("model"));
			Account.JevKey = StringOf(*Jev, TEXT("api_key"));
			Account.JevError = StringOf(*Jev, TEXT("error"));
		}
		const TSharedPtr<FJsonObject>* Keys = nullptr;
		if (Message->TryGetObjectField(TEXT("keys"), Keys) && Keys)
		{
			Account.DecisionKey = StringOf(*Keys, TEXT("decision"));
			Account.LlmKey = StringOf(*Keys, TEXT("llm"));
		}
		const FString Agent = StringOf(Message, TEXT("coding_agent")).ToLower();
		Account.bCodingAgentSent = !Agent.IsEmpty();
		Account.CodingAgent = CodingAgents().Contains(Agent) ? Agent : TEXT("opencode");
		const FString Provider = StringOf(Message, TEXT("llm_provider")).ToLower();
		Account.bLlmProviderSent = !Provider.IsEmpty();
		Account.LlmProvider = Provider.IsEmpty() ? TEXT("anthropic") : Provider;
		const TSharedPtr<FJsonObject>* Choices = nullptr;
		if (Message->TryGetObjectField(TEXT("run_choices"), Choices) && Choices) ParseRunChoices(*Choices, Account.RunChoices);
		Out = MoveTemp(Account);
		return true;
	}

	bool ParseRunChoices(const TSharedPtr<FJsonObject>& Json, FPlaytestRunChoices& Out)
	{
		if (!Json.IsValid()) return false;
		FPlaytestRunChoices Choices;
		Choices.bOffered = true;
		Choices.bCommandLine = BoolOf(Json, TEXT("command_line"), false);
		const TArray<TSharedPtr<FJsonObject>> Agents = ObjectsOf(Json, TEXT("agents"));
		for (const TSharedPtr<FJsonObject>& Agent : Agents)
		{
			const FString Id = StringOf(Agent, TEXT("id"));
			const FString AgentLabel = StringOf(Agent, TEXT("label"));
			for (const TSharedPtr<FJsonObject>& Model : ObjectsOf(Agent, TEXT("models")))
			{
				FPlaytestRunModel Item;
				Item.Agent = Id;
				Item.Agents.Add(Id);
				Item.Model = StringOf(Model, TEXT("id"));
				const FString ModelLabel = StringOf(Model, TEXT("label"));
				Item.Label = ModelLabel.IsEmpty() ? Item.Model : ModelLabel;
				Item.bPlayable = BoolOf(Model, TEXT("playable"), true) && !Item.Agents.IsEmpty();
				Item.Reason = StringOf(Model, TEXT("reason"));
				if (Agents.Num() > 1) Item.Label += TEXT(" · ") + (AgentLabel.IsEmpty() ? Id : AgentLabel);
				if (!Id.IsEmpty() && !Item.Model.IsEmpty() && Choices.Items.Num() < MaxRunModels) Choices.Items.Add(MoveTemp(Item));
			}
		}
		const TSharedPtr<FJsonObject>* Chosen = nullptr;
		if (Json->TryGetObjectField(TEXT("chosen"), Chosen) && Chosen && Chosen->IsValid())
		{
			Choices.Chosen.Agent = StringOf(*Chosen, TEXT("agent"));
			Choices.Chosen.Model = StringOf(*Chosen, TEXT("model"));
		}
		Out = MoveTemp(Choices);
		return true;
	}

	int32 FindRunModel(const FPlaytestRunChoices& Choices, const FPlaytestRunPick& Pick)
	{
		if (!Pick.IsSet()) return INDEX_NONE;
		for (int32 Index = 0; Index < Choices.Items.Num(); ++Index)
		{
			const FPlaytestRunModel& Item = Choices.Items[Index];
			if (Item.bPlayable && Item.Model == Pick.Model && Item.Agents.Contains(Pick.Agent)) return Index;
		}
		return INDEX_NONE;
	}

	int32 StartRunModel(const FPlaytestRunChoices& Choices, const FPlaytestRunPick& Project, bool bPickedHere, bool& bOutProjectMissing)
	{
		bOutProjectMissing = false;
		if (Project.IsSet() && (bPickedHere || !Choices.bCommandLine))
		{
			const int32 Found = FindRunModel(Choices, Project);
			if (Found != INDEX_NONE) return Found;
			bOutProjectMissing = true;
		}
		const int32 Chosen = FindRunModel(Choices, Choices.Chosen);
		return Chosen != INDEX_NONE ? Chosen : Choices.Items.IndexOfByPredicate([](const FPlaytestRunModel& Item) { return Item.bPlayable; });
	}

	FPlaytestRunPick PickOf(const FPlaytestRunModel& Item)
	{
		FPlaytestRunPick Pick;
		Pick.Agent = Item.Agent;
		Pick.Model = Item.Model;
		return Pick;
	}

	void AddRunPick(const TSharedRef<FJsonObject>& Frame, const FPlaytestRunChoices&, const FPlaytestRunModel& Item)
	{
		Frame->SetStringField(TEXT("agent"), Item.Agent);
		Frame->SetStringField(TEXT("model"), Item.Model);
	}

	const TArray<FString>& CodingAgents() { static const TArray<FString> Values = { TEXT("claude"), TEXT("codex"), TEXT("opencode") }; return Values; }
	FString AgentName(const FString& Agent)
	{
		const FString Id = Agent.TrimStartAndEnd().ToLower();
		if (Id == TEXT("claude")) return TEXT("Claude Code");
		return Id == TEXT("codex") ? FString(TEXT("Codex")) : FString(TEXT("OpenCode"));
	}
	FString AgentProvider(const FString& Agent)
	{
		const FString Id = Agent.TrimStartAndEnd().ToLower();
		if (Id == TEXT("claude")) return TEXT("anthropic");
		return Id == TEXT("codex") ? FString(TEXT("openai")) : FString();
	}
	const TArray<FString>& LlmProviders()
	{
		static const TArray<FString> Values = { TEXT("anthropic"), TEXT("openai"), TEXT("opencode"), TEXT("openrouter"), TEXT("deepseek"), TEXT("google") };
		return Values;
	}
	FString ProviderName(const FString& Provider)
	{
		static const TMap<FString, FString> Names = { { TEXT("anthropic"), TEXT("Anthropic") }, { TEXT("openai"), TEXT("OpenAI") },
			{ TEXT("opencode"), TEXT("OpenCode Zen") }, { TEXT("openrouter"), TEXT("OpenRouter") }, { TEXT("deepseek"), TEXT("DeepSeek") }, { TEXT("google"), TEXT("Gemini") } };
		const FString Id = Provider.TrimStartAndEnd().ToLower();
		const FString* Name = Names.Find(Id);
		return Name ? *Name : Id.IsEmpty() ? FString(TEXT("Anthropic")) : Provider.TrimStartAndEnd();
	}
	FString PickAgent(const FPlaytestAccount& Account, const FString& Saved)
	{
		const FString Id = (Account.bKnown && Account.bCodingAgentSent ? Account.CodingAgent : Saved).TrimStartAndEnd().ToLower();
		return CodingAgents().Contains(Id) ? Id : FString(TEXT("opencode"));
	}
	FString PickProvider(const FPlaytestAccount& Account, const FString& Saved)
	{
		const bool bFrameProvider = Account.bKnown && Account.bLlmProviderSent && (!Account.bCodingAgentSent || Account.CodingAgent == TEXT("opencode"));
		const FString Id = (bFrameProvider ? Account.LlmProvider : Saved).TrimStartAndEnd().ToLower();
		return LlmProviders().Contains(Id) ? Id : LlmProviders()[0];
	}
	FString SavedKeysLine(const FPlaytestAccount& Account)
	{
		TArray<FString> Saved;
		if (Account.bJevConfigured && !Account.JevKey.IsEmpty()) Saved.Add(ProviderName(Account.JevProvider) + TEXT(" Jev ") + Account.JevKey);
		if (!Account.LlmKey.IsEmpty()) Saved.Add(FString::Printf(TEXT("%s (%s) %s"), *AgentName(Account.CodingAgent), *ProviderName(Account.LlmProvider), *Account.LlmKey));
		return Saved.Num() ? TEXT("Saved on this computer: ") + FString::Join(Saved, TEXT(" · ")) : FString();
	}
}
