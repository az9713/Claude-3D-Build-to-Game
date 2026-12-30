#include "SiskinTour.h"
#include "SiskinPawn.h"
#include "AssetCompilingManager.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "RHI.h"
#include "UnrealClient.h"

FSiskinTour::FSiskinTour(const FString& File)
{
	TArray<FString> Lines;
	FFileHelper::LoadFileToStringArray(Lines, *File);
	for (const FString& Line : Lines)
	{
		TArray<FString> V;
		if (Line.ParseIntoArrayWS(V) < 5) continue;
		const auto N = [&V](int32 i) { return FCString::Atod(*V[i]); };
		Places.Add({FVector(N(0), -N(1), N(2)) * 100, FRotator(N(4), -N(3), 0)});
	}
	FParse::Value(FCommandLine::Get(), TEXT("TourShots="), Shots);
	FParse::Value(FCommandLine::Get(), TEXT("TourHold="), Hold);
	UE_LOG(LogTemp, Display, TEXT("SISKIN tour: %d places"), Places.Num());
}

void FSiskinTour::Frame(ASiskinPawn& Pawn)
{
	if (Count == -240) FAssetCompilingManager::Get().FinishAllCompilation();
	if (Count == 0)                          // contact: move a box as large as the drone from each place to the next
	{
		int32 Free = 0;
		TMap<FString, int32> Hits;
		for (int32 i = 0; i + 1 < Places.Num(); ++i)
		{
			FHitResult Hit;
			FCollisionQueryParams Q;
			Q.AddIgnoredActor(&Pawn);
			if (Pawn.GetWorld()->SweepSingleByChannel(Hit, Places[i].At, Places[i + 1].At, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeBox(FVector(15, 15, 5)), Q))
				{
				const UStaticMeshComponent* Mesh = Cast<UStaticMeshComponent>(Hit.GetComponent());
				++Hits.FindOrAdd(GetNameSafe(Mesh ? Mesh->GetStaticMesh() : nullptr));
			}
			else ++Free;
		}
		UE_LOG(LogTemp, Display, TEXT("SISKIN tour contact: %d steps are free"), Free);
		for (const auto& H : Hits) UE_LOG(LogTemp, Display, TEXT("SISKIN tour contact: %d steps stop at %s"), H.Value, *H.Key);
	}
	const int32 Stop = FMath::Max(Count, 0) / Hold, Step = FMath::Max(Count, 0) % Hold;
	if (Places.IsValidIndex(Stop))
	{
		// The camera looks up by CameraTilt. Lean the drone forward by the same angle, as in fast flight.
		FRotator Body = Places[Stop].View;
		Body.Pitch -= Pawn.CameraTilt;
		Pawn.SetActorLocationAndRotation(Places[Stop].At, Body);
		if (Count >= 0 && Step * 2 >= Hold - 1) Times.Add(FApp::GetDeltaTime() * 1000);
		if (Count >= 0 && Step == Hold - 1 && !Shots.IsEmpty())
			FScreenshotRequest::RequestScreenshot(Shots / FString::Printf(TEXT("%04d.png"), Stop), false, false);
	}
	else if (Stop >= Places.Num() + 10)
	{
		if (Times.Num())
		{
			Times.Sort();
			double Sum = 0;
			for (const float T : Times) Sum += T;
			const auto At = [this](double Part) { return Times[FMath::Min(int32(Part * Times.Num()), Times.Num() - 1)]; };
			UE_LOG(LogTemp, Display, TEXT("SISKIN TOUR %d frames: average %.2f ms (%.1f frames per second), median %.2f, 95%% %.2f, 99%% %.2f, longest %.2f ms"),
				Times.Num(), Sum / Times.Num(), 1000 * Times.Num() / Sum, At(0.5), At(0.95), At(0.99), Times.Last());
		}
		FPlatformMisc::RequestExitWithStatus(false, 0);
	}
	++Count;
}
